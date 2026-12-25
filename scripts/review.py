"""Review using the delivered encodes, never the white ink as a source of edge evidence."""

import base64
import io
import json
import math
from pathlib import Path

from alignment import measure
from media import reader
from PIL import Image, ImageDraw


def small(img, size):
    return img.resize(size, Image.Resampling.LANCZOS)


def jpeg(img):
    buff = io.BytesIO()
    img.save(buff, "JPEG", quality=93, subsampling=0)
    return "data:image/jpeg;base64," + base64.b64encode(buff.getvalue()).decode("ascii")


def inspect(d, out, notes, probes):
    w, h = d["width"], d["height"]
    n = d["frames"]
    focus = {}
    for i, s in enumerate(d["shots"], 1):
        picks = [a for a, b, _, _, _ in notes if b == s["id"]]
        f = picks[len(picks) // 2] if picks else (s["start"] + s["end"] - 1) // 2
        focus[f] = [f"{i:02d}", s["beat"]]
    columns = 3 if w >= h else 4
    if (len(focus) + 1) % columns == columns - 1 and n - d["reveal"] >= 4:
        f = d["reveal"] + round((n - 1 - d["reveal"]) * 0.38)
        focus[f] = [f"{len(d['shots']) + 1:02d}a", "骨架原位显影"]
    focus[n - 1] = [f"{len(d['shots']) + 1:02d}", d["brand"]]
    pick = sorted(set(focus) | {x[0] for x in notes})
    size = (min(w, 1080), max(1, round(h * min(w, 1080) / w)))
    frames, errors = [], []
    with reader(out / "clean.mp4", d, n, select=pick) as track:
        for f, rgb in zip(pick, track, strict=True):
            results = []
            for frame, sid, pen, path, mask in notes:
                if frame != f:
                    continue
                res = measure(rgb, path, pen, mask)
                res.update(frame=f, shot=sid, ink=pen["id"], edge=pen["edge"])
                results.append(res)
                errors.append(res)
            num, beat = focus.get(
                f,
                [
                    "",
                    next((s["beat"] for s in d["shots"] if s["start"] <= f < s["end"]), d["brand"]),
                ],
            )
            frames.append(
                dict(
                    f=f,
                    number=num,
                    beat=beat,
                    clean=jpeg(small(Image.fromarray(rgb), size)),
                    measures=results,
                )
            )
    # Independent verification of the decoded alpha at every non-occluded moving tip.
    missing = []
    total = 0
    with reader(out / "ink.mov", d, d["reveal"], "rgba") as track:
        for f, rgba in enumerate(track):
            for name, x, y in probes.get(f, []):
                total += 1
                if rgba[max(0, y - 3) : y + 4, max(0, x - 3) : x + 4, 3].max() < 96:
                    missing.append([name, f])
    cover = d.get("cover_frame", max(f for f in focus if f < d["reveal"]))
    seq = sorted(set(pick) | {cover})
    thumbs = []
    labels = []
    tw = min(420, w)
    th = round(tw * h / w)
    with reader(out / "film.mp4", d, n, select=seq) as track:
        for f, rgb in zip(seq, track, strict=True):
            image = Image.fromarray(rgb)
            if f in focus:
                thumbs.append(small(image, (tw, th)))
                labels.append(f"{focus[f][0]}     {f / d['fps']:.2f}s   /   f{f}")
            if f == cover:
                image.save(out / "cover.jpg", "JPEG", quality=96, subsampling=0)
            if f in pick:
                frames[pick.index(f)]["final"] = jpeg(small(image, size))
    cols = min(columns, len(thumbs))
    gap = 14
    sheet = Image.new(
        "RGB",
        (gap + cols * (tw + gap), gap + math.ceil(len(thumbs) / cols) * (th + gap + 24)),
        (17, 19, 21),
    )
    draw = ImageDraw.Draw(sheet)
    for i, thumb in enumerate(thumbs):
        x = gap + (i % cols) * (tw + gap)
        y = gap + (i // cols) * (th + gap + 24)
        sheet.paste(thumb, (x, y))
        draw.text((x, y + th + 4), labels[i], fill=(241, 207, 162))
    sheet.save(out / "contact.jpg", quality=94)
    payload = json.dumps(
        {
            "brand": d["brand"],
            "title": d["title"],
            "fps": d["fps"],
            "ratio": w / h,
            "frames": frames,
            "reveal": d["reveal"],
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    html = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    (out / "review.html").write_text(html.replace("/*DATA*/null", payload), encoding="utf-8")
    count = sum(1 for r in errors if r["status"] == "review")
    return dict(
        tip_tests=total,
        missing_tips=missing,
        review_samples=count,
        visual_samples=sum(1 for r in errors if r["status"] == "visual"),
        measurements=errors,
        attention=bool(count or missing or not total),
        scope="Local profiles on decoded V1. Check visible edges, holds, cuts, color, logo and sound by eye and ear.",
    )
