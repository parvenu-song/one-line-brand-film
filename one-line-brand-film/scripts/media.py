"""Local FFmpeg pipeline. Raw frames in presentation order, no shell or online sources."""

from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import subprocess
from fractions import Fraction

from design import local, require


def tools():
    for name in ("ffmpeg", "ffprobe"):
        require(shutil.which(name), f"Missing {name} on PATH")


def command():
    return [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-xerror",
        "-n",
        "-threads",
        "2",
        "-filter_threads",
        "2",
    ]


def digest(file):
    with file.open("rb") as src:
        h = hashlib.sha256()
        for block in iter(lambda: src.read(1024**2), b""):
            h.update(block)
    return h.hexdigest()


def probe(path, count=True):
    require(path.is_file(), f"Missing file: {path}")
    args = ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe"]
    if count:
        args += ["-count_frames"]
    fields = (
        "stream=codec_type,codec_name,width,height,nb_read_frames,avg_frame_rate,"
        "r_frame_rate,pix_fmt,sample_rate,channels,start_time,duration"
    )
    return json.loads(
        subprocess.check_output(args + ["-show_entries", fields, "-of", "json", str(path)])
    )["streams"]


def check_video(file, d, n, *, sound=False, output=False, alpha=False):
    streams = probe(file)
    video = [s for s in streams if s["codec_type"] == "video"]
    require(len(video) == 1, f"{file.name}: use one video stream")
    v = video[0]
    require((v["width"], v["height"]) == (d["width"], d["height"]), f"{file.name}: size mismatch")
    require(
        int(v["nb_read_frames"]) == n,
        f"{file.name}: expected {n} frames, found {v['nb_read_frames']}",
    )
    fps = d["fps"]
    require(
        all(Fraction(v[k]) == fps for k in ("avg_frame_rate", "r_frame_rate")),
        f"{file.name}: normalize to constant {fps} fps first",
    )
    if alpha:
        require(
            v["pix_fmt"] in ("argb", "rgba", "bgra", "yuva444p10le", "yuva444p12le"),
            f"{file.name}: missing alpha",
        )
    if output:
        audio = [s for s in streams if s["codec_type"] == "audio"]
        require(len(audio) == int(sound), f"{file.name}: unexpected audio layout")
        require(abs(float(v.get("start_time", 0))) < 0.5 / fps, f"{file.name}: late video")
        require(abs(float(v["duration"]) - n / fps) < 0.5 / fps, f"{file.name}: bad duration")
        if sound:
            a = audio[0]
            require(
                a["channels"] == 2
                and int(a["sample_rate"]) == 48000
                and abs(float(a["duration"]) - n / fps) < max(1 / fps, 0.025)
                and abs(float(a.get("start_time", 0))) < 0.025,
                "Mix format or sync mismatch",
            )
        subprocess.run(
            command()
            + [
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(file),
                "-map",
                "0:v:0",
                "-map",
                "0:a?",
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
    return streams


def png(path, d, mask=False):
    from PIL import Image

    with Image.open(path) as image:
        require(
            image.format == "PNG" and image.size == (d["width"], d["height"]),
            f"Expected full-canvas PNG: {path.name}",
        )
        if mask:
            return image.convert("L")
        rgba = image.convert("RGBA")
        lo, hi = rgba.getchannel("A").getextrema()
        require(lo == 0 and hi >= 180, f"{path.name}: supply visible artwork on transparency")
        return rgba


def preflight(d, root):
    tools()
    files = {}
    for key in ("file", "caption"):
        if d["mark"].get(key):
            name = d["mark"][key]
            png(local(root, name), d)
            files[name] = "PNG"
    for s in d["shots"]:
        for field in ("plate", "mask"):
            if not s.get(field):
                continue
            name = s[field]
            p = local(root, name)
            if field == "mask" and p.suffix.lower() == ".png":
                png(p, d, mask=True)
                files[name] = "mask"
            else:
                require(
                    p.suffix.lower() in (".mp4", ".mov", ".mkv", ".avi", ".webm"),
                    f"{name}: supply a local motion plate",
                )
                files[name] = check_video(p, d, s["end"] - s["start"])
    if d.get("audio"):
        name = d["audio"]["file"]
        audio = probe(local(root, name), count=False)
        require(
            len(audio) == 1
            and audio[0].get("codec_type") == "audio"
            and audio[0].get("channels") == 2
            and int(audio[0].get("sample_rate", 0)) == 48000
            and abs(float(audio[0]["duration"]) - d["frames"] / d["fps"]) < 1 / d["fps"],
            f"{name}: supply one full-length 48 kHz stereo mix",
        )
        files[name] = audio
    return files


@contextlib.contextmanager
def encoder(file, d, *, alpha=False, mix=None, crf=14):
    size = f"{d['width']}x{d['height']}"
    args = command() + [
        "-f",
        "rawvideo",
        "-s",
        size,
        "-framerate",
        str(d["fps"]),
        "-pix_fmt",
        "rgba" if alpha else "rgb24",
        "-i",
        "pipe:0",
    ]
    if mix is not None:
        args += [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(mix),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-ac",
            "2",
        ]
    else:
        args += ["-an"]
    if alpha:
        args += ["-c:v", "qtrle", "-pix_fmt", "argb"]
    else:
        args += [
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            str(crf),
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
        ]
    args += ["-map_metadata", "-1", "-threads", "3", str(file)]
    process = subprocess.Popen(args, stdin=subprocess.PIPE)
    try:
        yield process.stdin.write
    finally:
        try:
            process.stdin.close()
        finally:
            ret = process.wait()
            if ret:
                raise ValueError(f"FFmpeg failed writing {file.name} ({ret})")


@contextlib.contextmanager
def reader(path, d, n, fmt="rgb24", select=None):
    import numpy as np

    require(fmt in ("rgb24", "rgba", "gray"), "bad raw format")
    args = command() + [
        "-protocol_whitelist",
        "file,pipe",
        "-noautorotate",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
    ]
    indexes = range(n) if select is None else sorted(set(select))
    if select is not None:
        require(indexes and min(indexes) >= 0 and max(indexes) < n, "bad sample indexes")
        args += ["-vf", "select=" + "+".join(f"eq(n\\,{f})" for f in indexes)]
    args += ["-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", fmt, "pipe:1"]
    shape = (d["height"], d["width"]) + {"gray": (), "rgba": (4,), "rgb24": (3,)}[fmt]
    count = int(np.prod(shape))
    process = subprocess.Popen(args, stdout=subprocess.PIPE)

    def frames():
        for f in indexes:
            buf = process.stdout.read(count)
            require(len(buf) == count, f"Short read {path.name}, frame {f}")
            yield np.frombuffer(buf, np.uint8).reshape(shape)

    try:
        yield frames()
        extra = process.stdout.read(1)
        require(not extra, f"Unexpected frame count: {path.name}")
        require(process.wait() == 0, f"Bad decode: {path.name}")
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.terminate()
        process.wait()
