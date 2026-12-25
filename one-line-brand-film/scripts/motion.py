"""Make a local motion review page for a CFR MP4. Optional second source shares the edit clock."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "motion.html"


def inspect_video(file):
    file = Path(file).resolve(strict=True)
    if not file.is_file() or file.suffix.lower() not in (".mp4", ".webm"):
        raise ValueError("请选择本地 MP4 或 WebM")
    cmd = [
        "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-select_streams", "v:0", "-show_entries",
        "stream=avg_frame_rate,r_frame_rate,width,height:frame=best_effort_timestamp_time",
        "-of", "json", str(file),
    ]
    data = json.loads(subprocess.check_output(cmd))
    if not data.get("streams") or not data.get("frames"):
        raise ValueError("没有可读的视频帧")
    stream = data["streams"][0]
    times = [float(f["best_effort_timestamp_time"]) for f in data["frames"]]
    fps = None
    for key in ("r_frame_rate", "avg_frame_rate"):
        try:
            rate = float(Fraction(stream.get(key, "0")))
        except (ZeroDivisionError, ValueError):
            continue
        if rate <= 0:
            continue
        # Allow millisecond container rounding, but reject variable rates and nonzero starts.
        if all(abs(t - index / rate) <= min(.0011, .25 / rate) for index, t in enumerate(times)):
            fps = rate
            break
    if fps is None:
        raise ValueError("需要从零开始的固定帧率视频。请先在剪辑器里输出同一时间基准的审片文件")
    return dict(fps=fps, frames=len(times), width=stream["width"], height=stream["height"])


def local_uri(file, output):
    try:
        rel = os.path.relpath(Path(file).resolve(), output.resolve().parent)
    except ValueError as exc:
        raise ValueError("影片和页面需放在同一磁盘，以便用相对路径打开") from exc
    return quote(Path(rel).as_posix(), safe="/.")


def windows(rows, length):
    segments = []
    for name, start, end, beats in rows:
        a, b = int(start), int(end)
        points = [] if beats == "-" else [int(v) for v in beats.split(",")]
        if not name.strip() or not (0 <= a < b <= length) or any(i < a or i >= b for i in points):
            raise ValueError("核对片段名称、起止帧和落点。出点归下一段")
        segments.append(dict(name=name.strip(), start=a, end=b, beats=sorted(set(points))))
    return segments or [dict(name="全片", start=0, end=length, beats=[])]


def build(film, output, *, scenes=(), before=None, title="动作审片"):
    if output.suffix.lower() != ".html":
        raise ValueError("输出文件名需以 .html 结尾")
    spec = inspect_video(film)
    if before and inspect_video(before) != spec:
        raise ValueError("双片对照需要等时长、同帧率和同画幅的版本")
    data = dict(**spec, title=title, current=local_uri(film, output),
                prior=local_uri(before, output) if before else None,
                scenes=windows(scenes, spec["frames"]))
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    source = TEMPLATE.read_text(encoding="utf-8")
    if source.count("/*PROJECT*/null") != 1:
        raise ValueError("页面模板版本不匹配")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(source.replace("/*PROJECT*/null", encoded))
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("film", type=Path)
    p.add_argument("--before", type=Path)
    p.add_argument("--title", default="动作审片")
    p.add_argument("--scene", nargs=4, action="append", metavar=("NAME", "IN", "OUT", "POINTS"),
                   default=[], help="帧区间 [IN, OUT)，落点用英文逗号分隔，无落点可填 -")
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    try:
        data = build(args.film, args.out, scenes=args.scene, before=args.before, title=args.title)
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        p.error(str(exc))
    print(f"{len(data['scenes'])} 段，{data['fps']:.4g} fps。请用浏览器打开 {args.out} 检查动作。")


if __name__ == "__main__":
    main()
