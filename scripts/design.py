"""Plan I/O, non-destructive setup, structural checks and vector guides (stdlib)."""

from __future__ import annotations

import html
import json
import math
import re

VERSION = 1
MODES = (
    "gradient",
    "rising",
    "falling",
    "bright",
    "dark",
    "ridge",
    "groove",
    "bezel",
    "warm",
    "trajectory",
    "reflection",
)
FILE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,59}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def num(value):
    return type(value) in (int, float) and math.isfinite(value)


def whole(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def vector(value, n):
    return isinstance(value, list) and len(value) == n and all(map(num, value))


def save_json(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def load_json(path):
    with path.open(encoding="utf-8-sig") as src:
        return json.load(src)


def local(root, name):
    # Project files are data. No shell commands or remote input URLs.
    require(
        text(name)
        and not re.search(r"[:\\\x00-\x1f]", name)
        and all(p not in ("", ".", "..") for p in name.split("/")),
        f"Use a project-relative file name with / separators: {name!r}",
    )
    result = (root / name).resolve()
    require(result.is_relative_to(root.resolve()), f"Outside the project: {name}")
    return result


def make_dir(folder):
    require(not folder.exists(), f"Choose a new output directory: {folder}")
    folder.mkdir(parents=True, exist_ok=False)


def new_project(root, brand, size, fps, seconds):
    require(text(brand), "The brand must be nonempty")
    require(re.fullmatch(r"[0-9]+x[0-9]+", size), "Use WIDTHxHEIGHT")
    w, h = map(int, size.split("x"))
    require(
        all(whole(n, 128, 8192) and n % 2 == 0 for n in (w, h)),
        "Use even dimensions between 128 and 8192",
    )
    require(
        whole(fps, 1, 120) and num(seconds) and 2 <= seconds <= 3600, "Use 1–120 fps and 2–3600 s"
    )
    n = round(fps * seconds)
    require(n >= 4, "The requested duration must contain at least four frames")
    doc = dict(
        version=VERSION,
        brand=brand.strip(),
        title="",
        story="",
        width=w,
        height=h,
        fps=fps,
        frames=n,
        reveal=n - max(2, min(round(fps * 5.4), round(n * 0.18))),
        distribution="internal",
        mark={
            "file": "art/mark.png",
            "source": "",
            "scale": 0.42,
            "background": "#090a0b",
            "copy": "",
            "copy_source": "",
        },
        audio=None,
        shots=[],
    )
    make_dir(root)
    for sub in ("art", "plates", "audio", "sources"):
        (root / sub).mkdir()
    save_json(root / "plan.json", doc)
    save_json(root / "sources" / "ledger.json", {"brand": brand.strip(), "entries": []})
    return doc


def curve(shape):
    """Expand a polyline, a chain of cubic Beziers, or an elliptic arc."""
    if isinstance(shape, list):
        points = shape
    elif isinstance(shape, dict) and set(shape) == {"arc"}:
        a = shape["arc"]
        require(vector(a, 6) and min(a[2:4]) > 0 and 0 < abs(a[5]) <= 360, "Bad arc")
        x, y, rx, ry, start, sweep = a
        n = max(24, math.ceil(abs(sweep) * 1.5))
        angles = (math.radians(start + sweep * i / n) for i in range(n + 1))
        points = [[x + rx * math.cos(t), y + ry * math.sin(t)] for t in angles]
    elif isinstance(shape, dict) and set(shape) == {"cubic"}:
        p = shape["cubic"]
        require(
            isinstance(p, list)
            and len(p) >= 4
            and len(p) % 3 == 1
            and all(vector(v, 2) for v in p),
            "Bad cubic control points",
        )
        points = [p[0]]
        for i in range(0, len(p) - 1, 3):
            for step in range(1, 129):
                t = step / 128
                u = 1 - t
                weights = [u**3, 3 * u * u * t, 3 * u * t * t, t**3]
                points.append(
                    [
                        sum(w * pt[k] for w, pt in zip(weights, p[i : i + 4], strict=True))
                        for k in (0, 1)
                    ]
                )
    else:
        raise ValueError("Use [[x,y], ...], {arc: [...]}, or {cubic: [...]}")
    require(len(points) >= 2 and all(vector(v, 2) for v in points), "Bad polyline")
    require(
        sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False)) >= 2,
        "Zero-length stroke",
    )
    return points


def delta(ink, frame):
    keys = ink.get("offset", [])
    if not keys:
        return (0, 0)
    if frame <= keys[0][0]:
        return keys[0][1:]
    for (f, x, y), (g, u, v) in zip(keys, keys[1:], strict=False):
        if frame <= g:
            s = (frame - f) / (g - f)
            return (x + (u - x) * s, y + (v - y) * s)
    return keys[-1][1:]


def validate(d, root):
    require(isinstance(d, dict) and d.get("version") == VERSION, "Expected a v1 plan")
    for key in ("brand", "title", "story", "distribution"):
        require(text(d.get(key)), f"Write {key} before building")
    w, h, fps = d["width"], d["height"], d["fps"]
    require(all(whole(n, 128, 8192) and n % 2 == 0 for n in (w, h)), "Invalid canvas")
    require(whole(fps, 1, 120) and whole(d["frames"], 4, 3600 * fps), "Invalid fps or frames")
    require(whole(d["reveal"], 2, d["frames"] - 2), "Invalid reveal")
    require(whole(d.get("cover_frame", 0), 0, d["frames"] - 1), "Invalid cover_frame")
    mark = d["mark"]
    require(
        isinstance(mark, dict) and text(mark.get("source")),
        "Identify the exact mark and its source",
    )
    local(root, mark["file"])
    require(num(mark.get("scale")) and 0 < mark["scale"] <= 1, "mark.scale must be in (0,1]")
    require(re.fullmatch(r"#[0-9a-fA-F]{6}", mark.get("background", "")), "Expected #rrggbb")
    if mark.get("copy") or mark.get("caption"):
        require(
            text(mark.get("copy")) and text(mark.get("copy_source")) and mark.get("caption"),
            "A text lockup needs copy, copy_source and a transparent caption PNG",
        )
        local(root, mark["caption"])
    if d.get("audio") is not None:
        audio = d["audio"]
        require(isinstance(audio, dict) and text(audio.get("source")), "Identify the licensed mix")
        local(root, audio["file"])
    cursor, ids, pens = 0, set(), set()
    require(isinstance(d["shots"], list) and d["shots"], "Write a shot list before building")
    for shot in d["shots"]:
        sid = shot["id"]
        require(
            text(sid) and FILE_ID.fullmatch(sid) and sid.lower() not in ids,
            f"Bad or repeated shot id: {sid}",
        )
        ids.add(sid.lower())
        start, end = shot["start"], shot["end"]
        require(
            type(start) is int and start == cursor and whole(end, start + 1, d["reveal"]),
            f"{sid}: missing, overlapping, or empty frames at {cursor}",
        )
        cursor = end
        require(
            text(shot.get("beat")) and text(shot.get("source")), f"{sid}: write beat and source"
        )
        local(root, shot["plate"])
        if shot.get("mask"):
            local(root, shot["mask"])
        require(
            num(shot.get("carry", 0.65)) and 0 <= shot.get("carry", 0.65) <= 1,
            f"{sid}: carry must be 0–1",
        )
        require(isinstance(shot.get("ink"), list), f"{sid}: use ink: [] for a hold")
        for ink in shot["ink"]:
            tag = ink["id"]
            require(
                text(tag) and FILE_ID.fullmatch(tag) and tag.lower() not in pens,
                f"Bad or repeated ink id: {tag}",
            )
            pens.add(tag.lower())
            a, b = ink["span"]
            require(
                whole(a, start, end - 2) and whole(b, a + 2, end),
                f"{tag}: stroke must stay in shot",
            )
            require(
                text(ink.get("edge")) and ink.get("mode") in MODES,
                f"{tag}: identify the physical edge and mode",
            )
            require(
                whole(ink.get("snap", 0), 0, 32) and whole(ink.get("window", 8), 2, 48),
                f"{tag}: bad search band",
            )
            require(
                not ink.get("snap") or ink["mode"] not in ("trajectory", "reflection"),
                f"{tag}: fit only a physical edge",
            )
            points = curve(ink["path"])
            previous = -1
            offset = ink.get("offset", [])
            require(isinstance(offset, list), f"{tag}: offset must be a list")
            for key in offset:
                require(
                    vector(key, 3) and whole(key[0], max(start, previous + 1), end - 1),
                    f"{tag}: bad offset key",
                )
                previous = key[0]
            for _, dx, dy in [[0, 0, 0], *offset]:
                require(
                    all(0 <= x + dx < w and 0 <= y + dy < h for x, y in points),
                    f"{tag}: outside canvas",
                )
    require(cursor == d["reveal"] and pens, "Cover [0,reveal) once and include at least one stroke")
    return d


def guides(d, out):
    """Registration drawings and timing sheet. No third-party input embedded."""
    make_dir(out)
    w, h = d["width"], d["height"]
    monitor = out / "monitor"
    monitor.mkdir()
    old = []
    lines = [
        f"# {d['brand']} · {d['title']}",
        "",
        d["story"],
        "",
        f"{w} × {h} · {d['fps']} fps · [in, out) · {d['distribution']}",
        "",
        "表中素材文件名以 plan.json 所在目录为起点。定位图链接以本表所在目录为起点。",
        "",
    ]
    for i, shot in enumerate(d["shots"], 1):
        name = f"{i:02d}_{shot['id']}.svg"
        group = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
            '<rect width="100%" height="100%" fill="#17191d"/>',
        ]
        if not shot["ink"]:
            # Make an empty opening hold distinguishable from a failed export.
            group.append(
                f'<rect x="{w * 0.06}" y="{h * 0.06}" width="{w * 0.88}" height="{h * 0.88}" fill="none" stroke="#455261" stroke-dasharray="9 12" stroke-width="2"/>'
            )
            group.append(
                f'<text x="{w / 2}" y="{h * 0.14}" font-size="{min(w, h) * 0.03}" text-anchor="middle" font-family="sans-serif" fill="#e9c393">HOLD / {i:02d}</text>'
            )
        start_old = len(group)
        group.extend(
            f'<polyline points="{s}" fill="none" stroke="#59636b" stroke-width="2"/>' for s in old
        )
        start_current = len(group)
        lines += [
            f"## {i:02d}　{shot['beat']}",
            "",
            f"[{shot['start']}, {shot['end']})　[{shot['id']}]({name})　{shot['source']}",
            "",
            f"底片　`{shot['plate']}`　[透明监看线](monitor/{name})",
            "",
        ]
        if not shot["ink"]:
            lines.append("停笔。检查人物、动作和旧线的遮挡。")
        for ink in shot["ink"]:
            p = curve(ink["path"])
            points = " ".join(f"{x:.2f},{y:.2f}" for x, y in p)
            old.append(points)
            group.append(
                f'<polyline points="{points}" fill="none" stroke="#ffffff" stroke-width="{max(2, h / 320):.2f}"><title>{html.escape(ink["edge"])}</title></polyline>'
            )
            for (x, y), color in zip([p[0], p[-1]], ["#51ccb4", "#ffa356"], strict=True):
                group.append(
                    f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{max(4, h / 160):.1f}" fill="{color}"/>'
                )
            xy = " → ".join(f"({x:.2f}, {y:.2f})" for x, y in (p[0], p[-1]))
            lines += [
                f"- {ink['id']}　[{ink['span'][0]}, {ink['span'][1]})　{ink['edge']}　({ink['mode']})　{xy}"
            ]
        overlay = [group[0]]
        overlay.extend(
            v.replace("#59636b", "#b5c6cb").replace('fill="none"', 'opacity="0.45" fill="none"')
            for v in group[start_old:start_current]
        )
        overlay.extend(group[start_current:])
        overlay.append("</svg>")
        (monitor / name).write_text("\n".join(overlay), encoding="utf-8")
        group.append("</svg>")
        (out / name).write_text("\n".join(group), encoding="utf-8")
        lines.append("")
    lines += [
        f"## [{d['reveal']}, {d['frames']})　{d['mark']['source']}",
        "",
        f"图形　`{d['mark']['file']}`",
        "",
        "青点为起笔，橙点为收笔。灰线是之前的笔画。以上均为标准坐标，未加入现场校正。",
    ]
    (out / "shots.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
