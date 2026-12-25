"""Stream a shot list to an unmarked plate track, a straight-alpha drawing and the master."""

from __future__ import annotations

from contextlib import ExitStack

import numpy as np
from alignment import Pen, ease, progress
from design import local, save_json
from media import check_video, digest, encoder, png, reader
from PIL import Image, ImageColor, ImageDraw, ImageFilter

LZ = Image.Resampling.LANCZOS


def stroke(draw, path, width, color, zoom=1):
    coords = [tuple(p) for p in (path * zoom).round().astype(int).tolist()]
    draw.line(coords, fill=color, width=width, joint="curve")
    r = max(0.7 * zoom, (width - 1) * 0.5)
    for x, y in (coords[0], coords[-1]):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def ink_layer(size, runs, heads, mask=None):
    w, h = size
    low = min(size) / 1080
    aa = 3 if low < 0.8 else 2
    layer = Image.new("RGBA", size)
    if not runs:
        return layer
    bounds = np.array([(path.min(axis=0), path.max(axis=0)) for path, _ in runs])
    margin = round(max(15, 44 * low))
    x0, y0 = np.maximum(0, np.floor(bounds[:, 0, :].min(axis=0)).astype(int) - margin)
    x1, y1 = np.minimum([w, h], np.ceil(bounds[:, 1, :].max(axis=0)).astype(int) + margin + 1)
    tile = (int(x1 - x0), int(y1 - y0))
    alpha = Image.new("L", (aa * tile[0], aa * tile[1]))
    pen = ImageDraw.Draw(alpha)
    for path, opacity in runs:
        stroke(pen, path - [x0, y0], max(aa, round(aa * 3.2 * low)), round(255 * opacity), aa)
    alpha = alpha.resize(tile, LZ)
    shadow = Image.new("RGBA", tile, (6, 9, 13, 0))
    shadow.putalpha(
        alpha.filter(ImageFilter.GaussianBlur(max(1.15, 2.4 * low))).point(lambda v: v * 0.77)
    )
    white = Image.new("RGBA", tile, (255, 254, 247, 0))
    white.putalpha(alpha)
    patch = Image.alpha_composite(shadow, white)
    for x, y, power in heads:
        r = max(12, int(33 * low))
        u, v = np.mgrid[-r : r + 1, -r : r + 1]
        rho2 = (u * u + v * v) / (max(0.4, low) ** 2)
        bloom = np.exp(-rho2 / 290) * 0.47 + np.exp(-rho2 / 30) * 0.87
        core = np.exp(-rho2 / 20)
        tip = np.stack(
            [
                np.full_like(core, 255),
                164 + 90 * core,
                74 + 179 * core,
                np.minimum(1, bloom) * 255 * power,
            ],
            axis=2,
        )
        patch.alpha_composite(
            Image.fromarray(tip.astype(np.uint8)), (round(x - x0) - r, round(y - y0) - r)
        )
    if mask is not None:
        opacity = np.asarray(patch.getchannel("A"), dtype=np.uint16)
        patch.putalpha(
            Image.fromarray(((opacity * (255 - mask[y0:y1, x0:x1]) + 127) // 255).astype(np.uint8))
        )
    layer.paste(patch, (int(x0), int(y0)))
    return layer


def paste(base, rgba):
    out = base.copy()
    out.paste(rgba, mask=rgba.getchannel("A"))
    return out


def shot_frames(s, d, base, prior, notes, probes):
    """Only current objects borrow a measured offset. Old strokes stay at their anchors."""
    n = s["end"] - s["start"]
    last = s["end"] == d["reveal"]
    pens = [Pen(spec) for spec in s["ink"]]
    size = (d["width"], d["height"])
    with ExitStack() as stack:
        plates = stack.enter_context(reader(local(base, s["plate"]), d, n))
        masktrack = mask = None
        if s.get("mask"):
            mp = local(base, s["mask"])
            if mp.suffix.lower() == ".png":
                mask = np.asarray(png(mp, d, mask=True))
            else:
                masktrack = stack.enter_context(reader(mp, d, n, "gray"))
        for f, rgb in enumerate(plates, s["start"]):
            if masktrack is not None:
                mask = next(masktrack)
            fade = ease((f - s["end"] + min(14, n) + 1) / min(14, n)) if last else 0.0
            carry = s.get("carry", 0.6 if pens else 0.26)
            carry = carry + (1 - carry) * fade
            active = [(p, carry) for p in prior] if carry > 0.001 else []
            tips = []
            for pen in pens:
                if f < pen.a:
                    continue
                path = pen.path(f, rgb, mask)
                settle = ease((f - pen.b + 1) / max(1, s["end"] - pen.b))
                path = path * (1 - settle) + pen.ideal * settle
                ratio = progress(pen.a, pen.b, f)
                count = 1 + round((len(path) - 1) * ratio)
                alpha = 1 - (1 - carry) * ease((f - pen.b + 1) / 10) * (1 - fade)
                active.append((path[:count], alpha))
                if f < pen.b:
                    power = ease((f - pen.a + 1) / 4) * ease((pen.b - f) / 4)
                    tips.append((*path[count - 1], power))
                    x, y = np.rint(path[count - 1]).astype(int)
                    if 0 <= x < size[0] and 0 <= y < size[1] and (mask is None or mask[y, x] < 64):
                        probes.setdefault(f, []).append((pen.data["id"], int(x), int(y)))
                if f in pen.frames:
                    notes.append((f, s["id"], pen.data, path.copy(), mask))
            overlay = ink_layer(size, active, tips, mask)
            yield f, Image.fromarray(rgb), overlay
    prior.extend(p.ideal for p in pens)


def reveal(d, base, all_paths, last_plate, last_ink):
    """Grow inside the supplied alpha, then scale the exact artwork as one piece."""
    spec = d["mark"]
    art = png(local(base, spec["file"]), d)
    caption = png(local(base, spec["caption"]), d) if spec.get("caption") else None
    size = art.size
    bg = Image.new("RGB", size, ImageColor.getrgb(spec["background"]))
    w, h = size
    count = d["frames"] - d["reveal"]
    for i in range(count):
        t = i / (count - 1)
        frame = Image.blend(last_plate, bg, ease(t / 0.29)) if t < 0.29 else bg
        if t < 0.34:
            ink = last_ink.copy()
            ink.putalpha(
                ink.getchannel("A").point(lambda x, t=t: x * (1 - ease((t - 0.09) / 0.25)))
            )
            frame = paste(frame, ink)
        if t < 0.39:
            form = art.copy()
            alpha = Image.new("L", size)
            draw = ImageDraw.Draw(alpha)
            k = ease(t / 0.39)
            for path in all_paths:
                stroke(draw, path, max(2, int(min(size) * (0.003 + 0.33 * k))), 255)
            ramp = np.asarray(alpha, dtype=np.float32) / 255
            m = (ramp + (1 - ramp) * ease((t - 0.19) / 0.20)) * ease(t / 0.14)
            form.putalpha(
                Image.fromarray(np.rint(m * np.asarray(art.getchannel("A"))).astype(np.uint8))
            )
        else:
            form = art
        scale = 1 - (1 - spec["scale"]) * ease((t - 0.36) / 0.34)
        if scale < 1:
            form = form.resize((max(1, round(w * scale)), max(1, round(h * scale))), LZ)
        result = frame.copy()
        result.paste(form, ((w - form.width) // 2, (h - form.height) // 2), form.getchannel("A"))
        if caption and t > 0.59:
            title = caption.copy()
            title.putalpha(
                caption.getchannel("A").point(lambda v, t=t: v * ease((t - 0.59) / 0.17))
            )
            result = paste(result, title)
        yield result


def run(d, base, out):
    """Write separate layers. Keep the mark in V1 after the handoff."""
    from review import inspect

    prior, notes, probes = [], [], {}
    v1, v2, mp4 = [out / f for f in ("clean.mp4", "ink.mov", "film.mp4")]
    sound = local(base, d["audio"]["file"]) if d.get("audio") else None
    with encoder(v1, d, crf=12) as clean, encoder(mp4, d, mix=sound) as final:
        with encoder(v2, d, alpha=True) as ink:
            for s in d["shots"]:
                print(s["id"], s["start"], s["end"], flush=True)
                for _, plate, overlay in shot_frames(s, d, base, prior, notes, probes):
                    ink(overlay.tobytes())
                    clean(plate.tobytes())
                    final(paste(plate, overlay).tobytes())
        for result in reveal(d, base, prior, plate, overlay):
            pixels = result.tobytes()
            clean(pixels)
            final(pixels)
    records = {}
    for filename, count, alpha, audio in [
        (v1, d["frames"], False, False),
        (v2, d["reveal"], True, False),
        (mp4, d["frames"], False, sound is not None),
    ]:
        streams = check_video(filename, d, count, sound=audio, alpha=alpha, output=True)
        records[filename.name] = dict(streams=streams, sha256=digest(filename))
    report = inspect(d, out, notes, probes)
    report.update(
        files=records,
        brand=d["brand"],
        title=d["title"],
        version=d["version"],
        distribution=d["distribution"],
        sound=bool(sound),
    )
    save_json(out / "report.json", report)
    save_json(
        out / "timeline.json",
        dict(
            brand=d["brand"],
            fps=d["fps"],
            frames=d["frames"],
            tracks={"V1": ["clean.mp4", 0, d["frames"]], "V2": ["ink.mov", 0, d["reveal"]]},
            mix=d.get("audio"),
            mark=d["mark"],
            shots=d["shots"],
        ),
    )
    return report
