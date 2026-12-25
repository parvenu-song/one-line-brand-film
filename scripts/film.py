#!/usr/bin/env python3
"""Small, offline production tools for the One Line Brand Film skill."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from design import guides, load_json, make_dir, new_project, validate


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="command", required=True)
    actions.add_parser("doctor", help="Check local render dependencies")
    new = actions.add_parser("new", help="Create a new blank production workspace")
    new.add_argument("brand")
    new.add_argument("--out", required=True, type=Path)
    new.add_argument("--size", default="1920x1080")
    new.add_argument("--seconds", type=float, default=30.0)
    new.add_argument("--fps", type=int, default=30)
    for name, desc in (
        ("check", "Validate timing, paths and source fields"),
        ("guides", "Export vector guides and a timing sheet"),
        ("render", "Composite, export and decode-check all tracks"),
    ):
        p = actions.add_parser(name, help=desc)
        p.add_argument("plan", type=Path)
        if name == "check":
            p.add_argument("--media", action="store_true", help="Also inspect assets with FFprobe")
        else:
            p.add_argument("--out", required=True, type=Path)
    return cli


def doctor():
    checks = {"python >= 3.10": sys.version_info >= (3, 10)}
    checks.update({m: bool(importlib.util.find_spec(m)) for m in ("PIL", "numpy")})
    for name in ("ffmpeg", "ffprobe"):
        checks[name] = bool(shutil.which(name))
    if checks["ffmpeg"]:
        enc = subprocess.check_output(
            ["ffmpeg", "-hide_banner", "-encoders"], encoding="utf-8", errors="replace"
        )
        for codec in ("libx264", "qtrle", "aac"):
            checks[codec] = any(line.split()[1:2] == [codec] for line in enc.splitlines())
    for key, ok in checks.items():
        print("OK" if ok else "MISSING", key)
    return 0 if all(checks.values()) else 1


def main(args=None):
    p = parser()
    a = p.parse_args(args)
    try:
        if a.command == "doctor":
            return doctor()
        if a.command == "new":
            new_project(a.out, a.brand, a.size, a.fps, a.seconds)
            print(a.out / "plan.json")
            return 0
        root = a.plan.resolve().parent
        d = validate(load_json(a.plan), root)
        print(f"{d['brand']} | {len(d['shots'])} shots + lockup | {d['frames']} frames")
        if a.command == "guides":
            guides(d, a.out)
            print(a.out / "shots.md")
        if a.command == "render" or getattr(a, "media", False):
            from media import preflight

            inputs = preflight(d, root)
            print(len(inputs), "local files checked")
        if a.command == "render":
            from render import run

            make_dir(a.out)
            report = run(d, root, a.out)
            print(a.out / "film.mp4")
            print(a.out / "review.html")
            print(
                "REVIEW ALIGNMENT"
                if report["attention"]
                else "DECODED | inspect story, alignment, logo and sound"
            )
            if report["attention"]:
                return 3
        return 0
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        ZeroDivisionError,
        ImportError,
        OSError,
        subprocess.SubprocessError,
    ) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
