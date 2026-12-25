#!/usr/bin/env python3
"""An offline cinematography exercise. All plates, symbol and lettering are drawn here."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from design import guides, make_dir, save_json, validate
from media import encoder, tools
from PIL import Image, ImageDraw

PI = np.pi


def sat(x):
    return np.clip(x, 0, 1)


def mix(a, b, t):
    t = np.asarray(t, np.float32)[..., None]
    return a * (1 - t) + b * t


def rgb(r, g, b):
    return np.array([r, g, b], np.float32)


def gauss(x):
    return np.exp(-np.square(x))


def color(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def glow(a, v, c):
    return a + v[..., None] * c


def field(h, w, rng):
    a = np.zeros((h, w), np.float32)
    for k, amount in [(6, 0.53), (17, 0.23), (39, 0.12), (87, 0.07), (160, 0.04), (370, 0.02)]:
        low = rng.normal(size=(k, max(1, k // 2))).astype(np.float32)
        a += amount * np.asarray(Image.fromarray(low).resize((w, h), Image.Resampling.BILINEAR))
    return a


def plan(w, h):
    x, y, r = (w - 1) / 2, (h - 1) / 2, h * 0.286
    parts = [
        {"arc": [x, y, r, r, 180, 180]},
        [[x + 1.32 * r, y], [x - 1.32 * r, y]],
        {"arc": [x, y, r, r, 180, -180]},
    ]
    records = []

    def scene(name, a, b, action, edge="", pen=0, mode="", span=None, carry=0.62):
        ink = (
            []
            if not edge
            else [
                {
                    "id": name + "-edge",
                    "span": span,
                    "edge": edge,
                    "mode": mode,
                    "path": parts[pen],
                    "window": max(3, round(h / 155)),
                }
            ]
        )
        records.append(
            dict(
                id=name,
                start=a,
                end=b,
                beat=action,
                plate=f"plates/{name}.mp4",
                source="demo.py · original procedural animation",
                carry=carry,
                ink=ink,
            )
        )

    scene(
        "setting", 0, 75, "太阳落到海面，半轮日光留在水上。", "日轮的上半弧", 0, "falling", [8, 67]
    )
    scene(
        "optic",
        75,
        143,
        "航标灯接过余晖，一道光从透镜中扫过。",
        "透镜中央的横向光缝",
        1,
        "bright",
        [81, 135],
    )
    scene("passage", 143, 198, "灯塔扫过夜海，归船进入光里。", carry=0.11)
    scene(
        "window",
        198,
        282,
        "船舱圆窗接住远处的光，下半弧补成一圈。",
        "舷窗下半圈的内边缘",
        2,
        "falling",
        [204, 264],
        0.63,
    )
    return dict(
        version=1,
        brand="暮航",
        title="接班",
        story="太阳隐去以后，航标灯替它照亮归途。",
        width=w,
        height=h,
        fps=30,
        frames=360,
        reveal=282,
        cover_frame=241,
        distribution="internal demo · fictional marine light",
        audio=None,
        mark=dict(
            file="art/mark.png",
            source="demo.py · original fictitious beacon symbol",
            scale=0.46,
            background="#080f17",
            copy="MUHANG",
            copy_source="demo.py · fictional name, custom lettering",
            caption="art/type.png",
        ),
        shots=records,
    )


def emblem(d, root):
    """Wide beam, two disjoint arcs. No font file, licensed name, or downloaded art."""
    w, h = d["width"], d["height"]
    aa = 3
    size = (aa * w, aa * h)
    x, y = size[0] / 2, size[1] / 2
    r = aa * h * 0.286
    img = Image.new("RGBA", size)
    pen = ImageDraw.Draw(img)
    band = round(r * 0.183)
    for start, end, c in [(188, 352, "#ffae56"), (8, 172, "#66b9ce")]:
        box = [x - r - band / 2, y - r - band / 2, x + r + band / 2, y + r + band / 2]
        pen.arc(box, start, end, fill=c, width=band)
    # The beam narrows as it enters the aperture.
    pen.polygon(
        [
            (x + 1.32 * r, y),
            (x + 0.18 * r, y + 0.1 * r),
            (x - 1.32 * r, y + 0.044 * r),
            (x - 1.32 * r, y - 0.044 * r),
            (x + 0.18 * r, y - 0.1 * r),
        ],
        fill="#fff6e4",
    )
    img.resize((w, h), Image.Resampling.LANCZOS).save(root / "art" / "mark.png")
    img = Image.new("RGBA", size)
    pen = ImageDraw.Draw(img)
    glyphs = [
        [(0, 1), (0, 0), (0.4, 0.58), (0.8, 0), (0.8, 1)],
        [
            (0, 0),
            (0, 0.69),
            (0.057, 0.871),
            (0.21, 0.989),
            (0.40, 1.01),
            (0.59, 0.989),
            (0.743, 0.871),
            (0.80, 0.69),
            (0.80, 0),
        ],
        [(0, 0), (0, 1), None, (0, 0.50), (0.80, 0.50), None, (0.80, 0), (0.80, 1)],
        [(-0.02, 1), (0.4, 0), (0.82, 1), None, (0.154, 0.61), (0.646, 0.61)],
        [(0, 1), (0, 0), (0.80, 1), (0.80, 0)],
        [
            (0.81, 0.155),
            (0.627, 0.02),
            (0.39, 0),
            (0.19, 0.065),
            (0.04, 0.233),
            (-0.01, 0.47),
            (0.02, 0.726),
            (0.155, 0.91),
            (0.366, 1),
            (0.609, 0.98),
            (0.8, 0.88),
            (0.8, 0.55),
            (0.46, 0.55),
        ],
    ]
    z = h * aa * 0.037
    for i, glyph in enumerate(glyphs):
        pts = []
        for p in glyph + [None]:
            if p is not None:
                pts.append(
                    (x + ((i - 2.5) * 1.395 + p[0] - 0.4) * z, y + aa * h * 0.201 + p[1] * z)
                )
            elif pts:
                pen.line(pts, fill="#fff6e4", width=max(2, round(z * 0.083)), joint="curve")
                pts = []
    img.resize((w, h), Image.Resampling.LANCZOS).save(root / "art" / "type.png")


class Coast:
    """Projection from a fixed camera. Waves travel in world space, not in the graphic."""

    def __init__(self, d, night):
        h, w = d["height"], d["width"]
        self.h, self.w = h, w
        rng = np.random.default_rng(382)
        y, x = np.mgrid[:h, :w].astype(np.float32)
        x = (x - (w - 1) / 2) / (h / 2)
        y = (y - (h - 1) / 2) / (h / 2)
        self.x, self.y = x, y
        self.r = np.hypot(x, y)
        self.grain = rng.standard_normal((h, w)).astype(np.float32)
        self.haze = field(h, w, rng)
        self.tx = -0.59 if night == 1 else 0.103
        self.ty = -0.195 if night == 1 else -0.126
        self.night = night
        self.cut = h // 2
        self.sky = self.make_sky()
        self.coastline = self.land(rng)
        self.pier = self.tower() if night else None
        self.ports = self.ring() if night == 2 else None
        sx, sy = x[self.cut :], y[self.cut :]
        z = 1 / (sy + 0.072)
        self.waves = []
        for i in range(9):
            a = rng.uniform(-1.08, 1.08)
            k = 12 * 1.55**i
            phase = k * (z + 0.17 * a * sx * z) + 1.7 * np.sin((a * 4 + 2.5) * sx * z + 0.36 * sy)
            self.waves.append((phase.astype(np.float32), 1.8 * (1.24**i), 0.28 * 0.79**i))
        self.grain2 = field(h // 2, w, rng)

    def make_sky(self):
        x, y, r = self.x, self.y, self.r
        t = sat(-y)
        cloud = self.haze
        if not self.night:
            im = mix(rgb(254, 152, 71), rgb(25, 44, 67), t**0.73)
            im = glow(im, gauss(x / 0.91) * gauss((y + 0.21) / 0.68), rgb(76, 37, 13))
            im = glow(im, (cloud * 0.35 - 0.07) * gauss((y + 0.44) / 0.54), rgb(53, 49, 43))
            # Limb darkening and a narrow atmospheric fringe.
            disk = mix(rgb(255, 142, 43), rgb(255, 246, 183), sat(-y / 0.66) ** 0.86)
            disk = glow(disk, gauss(r / 0.41), rgb(2, 32, 32))
            im = mix(im, disk, sat((0.572 - r) * self.h * 0.42 + 0.5))
            im = glow(im, gauss((r - 0.572) / 0.068), rgb(4, 7, 6))
            im = glow(im, -sat(cloud - 0.49) * gauss((y + 0.17) / 0.25), rgb(33, 49, 41))
        else:
            im = mix(rgb(75, 79, 91), rgb(6, 14, 30), t**0.62)
            im = glow(im, gauss((x - 0.76) / 1.3) * gauss(y / 0.135), rgb(85, 31, 0))
            im = glow(im, cloud * gauss((y + 0.29) / 0.49), rgb(12, 16, 21))
            im = glow(im, np.maximum(0, self.grain - 3.48) * sat(-y * 2), rgb(160, 189, 210))
        return im

    def land(self, rng):
        x, y = self.x, self.y
        composite = np.zeros((self.h, self.w, 4), np.float32)
        for i in range(4):
            t = np.linspace(0, 1, self.w)
            rnd = np.zeros(self.w)
            for n, amp in [(9, 0.039), (35, 0.014), (98, 0.007), (202, 0.004), (500, 0.002)]:
                rnd += np.interp(t, np.linspace(0, 1, n), rng.standard_normal(n)) * amp
            if self.night:
                head = -0.12 * (0.72 + 0.18 * i) * sat((-x - 0.10 * i + 0.1) * 0.8)
                if self.night == 2:
                    head = -0.03 * sat(0.64 - x)
                line = head + rnd * (0.83 - 0.12 * i) - 0.036 + i * 0.017
                c = rgb(46, 58, 73) * (1 - i * 0.23)
                if i == 3:
                    line = (
                        -0.023
                        + (0.06 * (x - self.tx))
                        + rnd * 0.17
                        + 0.17 * sat(x - self.tx - 0.02)
                    )
                    line += 0.045 * sat((self.tx - x - 0.2) * 3.6)
                    line = np.minimum(line, -0.023 * gauss((x - self.tx) / 0.1))
            else:
                line = (
                    -sat((abs(x) - (0.622 + i * 0.165)) * 0.73) * (0.21 - 0.024 * i)
                    + 0.004
                    + 0.026 * i
                    + rnd * 0.82
                )
                line = np.maximum(line, 0.027 - sat((abs(x) - 0.60) * 9))
                c = rgb(141, 84, 65) * (1 - 0.25 * i)
            alpha = sat((y - line) * self.h * 0.37) * sat(1 - y * self.h * 4)
            composite[:, :, :3] = mix(composite[:, :, :3], c, alpha)
            composite[:, :, 3] = np.maximum(composite[:, :, 3], alpha)
        return composite

    def tower(self):
        s = self.h
        unit = -self.ty
        p = Image.new("RGBA", (2 * self.w, 2 * self.h))
        draw = ImageDraw.Draw(p)

        def xy(x, y):
            return round(self.w + s * (self.tx + unit * x)), round(
                self.h + s * (self.ty + unit * y)
            )

        def box(x1, y1, x2, y2, c):
            draw.rectangle([xy(x1, y1), xy(x2, y2)], fill=c)

        def poly(pts, c):
            draw.polygon([xy(*v) for v in pts], fill=c)

        dark = (12, 20, 29)
        lit = (187, 123, 68)
        poly([(-0.09, 0.09), (0.09, 0.09), (0.16, 0.91), (-0.16, 0.91)], (42, 50, 61))
        poly([(-0.09, 0.09), (0.022, 0.09), (-0.011, 0.91), (-0.16, 0.91)], dark)
        for i in range(3):
            box(0.033, 0.24 + i * 0.225, 0.064, 0.307 + i * 0.225, lit if i == 1 else dark)
        for x in np.linspace(-0.185, 0.185, 7):
            box(x, -0.023, x + 0.006, 0.103, dark)
        box(-0.195, -0.03, 0.195, -0.012, dark)
        box(-0.186, 0.09, 0.186, 0.13, dark)
        box(-0.104, -0.085, 0.104, 0.064, (242, 178, 103))
        poly([(-0.145, -0.085), (0.145, -0.085), (0.02, -0.204), (-0.015, -0.204)], dark)
        box(-0.007, -0.313, 0.008, -0.19, dark)
        for x in [-0.11, -0.06, 0.055, 0.10]:
            box(x, -0.086, x + 0.014, 0.074, dark)
        box(-0.54, 0.705, -0.13, 0.914, dark)
        poly([(-0.58, 0.705), (-0.363, 0.59), (-0.12, 0.705)], dark)
        box(-0.31, 0.755, -0.262, 0.828, (223, 150, 81))
        return np.asarray(p.resize((self.w, self.h), Image.Resampling.LANCZOS), dtype=np.float32)

    def ring(self):
        x, y, r, g = self.x, self.y, self.r, self.grain
        a = np.arctan2(y, x)
        var = 0.08 + 0.92 * gauss((a + 0.8) / 1.12) + 0.61 * gauss((a - 2.42) / 0.49)
        surface = (0.47 + 0.54 * var) * (0.87 + 0.13 * np.sin(814 * r + g))
        metal = rgb(23, 28, 35) + (surface * gauss((r - 0.657) / 0.047))[..., None] * rgb(
            68, 44, 19
        )
        light = (
            gauss((r - 0.581) / 0.027) * 0.51
            + 0.44 * gauss((r - 0.631) / 0.006)
            + 0.56 * gauss((r - 0.707) / 0.007)
        )
        light += 0.12 * gauss((r - 0.695) / 0.039) * np.maximum(0, 1 + g)
        light += 0.66 * gauss((r - 0.582) / 0.004)
        metal = glow(metal, light * (0.71 + var), rgb(135, 107, 67))
        metal *= (1 - 0.79 * gauss((r - 0.608) / 0.013) - 0.83 * gauss((r - 0.716) / 0.013))[
            ..., None
        ]
        for t in np.arange(12) * PI / 6 + 0.134:
            dx = x - 0.661 * np.cos(t)
            dy = y - 0.661 * np.sin(t)
            b = np.hypot(dx, dy)
            metal *= (1 - 0.85 * gauss(b / 0.029))[..., None]
            metal = glow(metal, (0.8 + dy * 23) * gauss((b - 0.014) / 0.003), rgb(142, 98, 53))
        metal = glow(metal, 0.35 * self.haze + 0.25 * g, rgb(10, 10, 11))
        return metal * (0.12 + 0.88 * sat(1 - (r - 0.73) * 4))[..., None]

    def water(self, t, beam):
        y, x = self.y[self.cut :], self.x[self.cut :]
        elev = np.zeros_like(x)
        for phase, speed, a in self.waves:
            elev += a * np.sin(phase - speed * t)
        elev += self.grain2 * 0.116
        shade = sat(0.45 + elev)
        # A handful of sloping facets catch the source. Foreshortening increases at the horizon.
        if self.night:
            water = mix(rgb(4, 13, 22), rgb(57, 82, 95), shade**1.6)
            img = mix(water, rgb(41, 51, 62), 0.6 * gauss(y / 0.044))
            trail = gauss((x - self.tx + 0.05 * elev) / (0.028 + 0.19 * y))
            dots = sat((elev + 0.21) * 2.8) ** 4
            img = glow(
                img, trail * dots * np.exp(-2.35 * y) * (0.37 + beam * 0.63), rgb(288, 157, 60)
            )
            lining = gauss((x - 0.74) / 0.68) * np.exp(-4 * y) * shade
            return glow(img, lining, rgb(90, 35, 10))
        water = mix(rgb(8, 20, 34), rgb(160, 89, 60), shade**1.35)
        water = glow(water, gauss(y / 0.054) * shade, rgb(65, 31, 14))
        breadth = 0.44 + 0.17 * y
        band = sat(1.06 - ((x + 0.24 * elev) / breadth) ** 2)
        glitter = sat((elev + 0.18) * 2.74 + gauss(y / 0.028) * 0.2)
        water = glow(water, gauss(x / 0.91) * gauss(y / 0.53), rgb(54, 24, 5))
        return glow(water, band * glitter**2 * np.exp(-y * 0.8), rgb(310, 212, 89))

    def render(self, u):
        x, y = self.x, self.y
        t = u * 2.54
        pulse = 0.12 + 0.88 * gauss((u - 0.58) / 0.135)
        sky = self.sky.copy()
        if self.night:
            xx, yy = x - self.tx, y - self.ty
            slope = (u - 0.59) * 0.33
            along = np.abs(yy - xx * slope)
            shaft = gauss(along / (0.009 + abs(xx) * 0.064)) * sat(xx * 60) * gauss(xx / 1.55)
            sky = glow(sky, shaft * (0.47 + 0.118 * self.haze + 0.44 * pulse), rgb(220, 174, 92))
        else:
            sky = glow(sky, np.roll(self.haze, int(u * 14), axis=1) * gauss(y / 0.3), rgb(5, 7, 8))
        im = mix(sky, self.coastline[:, :, :3], self.coastline[:, :, 3])
        im[self.cut :] = self.water(t, pulse)
        if self.night:
            im = mix(im, self.pier[:, :, :3], self.pier[:, :, 3] / 255)
            f = (
                gauss(xx / 0.146) * gauss(yy / 0.12) * 0.46
                + gauss(xx / 0.74) * gauss(yy / 0.005) * 0.53
                + gauss(xx / 0.032) * gauss(yy / 0.031) * 3
            )
            im = glow(im, f * (0.4 + pulse * 0.83), rgb(255, 181, 85))
            if self.night == 1:
                # The cabin light and mast bob with the vessel. Wake fades astern.
                bx = 0.19 + u * 0.33
                by = 0.122 + 0.007 * np.sin(12 * u)
                dx = x - bx
                dy = y - by + 0.029 * np.sin(9 * u) * dx
                body = (
                    (dy <= 0.018)
                    & (dy > -0.011 + dx * 0.03)
                    & (abs(dx + 0.009) < 0.109 - dy * 0.84)
                )
                body |= (abs(dx + 0.012) < 0.041) & (dy <= -0.005) & (dy > -0.045)
                body |= (abs(dx - 0.012) < 0.002) & (dy < -0.04) & (dy > -0.117)
                im = mix(im, rgb(6, 12, 17), body)
                for d in [-0.038, -0.016, 0.006]:
                    im = glow(
                        im, gauss((dx - d) / 0.006) * gauss((dy + 0.03) / 0.006), rgb(280, 164, 65)
                    )
                im = glow(
                    im, gauss((dx - 0.012) / 0.004) * gauss((dy + 0.12) / 0.004), rgb(290, 64, 17)
                )
                wake = (
                    sat((-dx - 0.075) * 36)
                    * gauss(dx / 0.38)
                    * gauss((dy - 0.019 + 0.073 * dx) / 0.012)
                )
                im = glow(im, wake * (0.45 + self.grain * 0.15), rgb(74, 96, 94))
            else:
                rim = self.ports
                im *= (1 - 0.74 * gauss((self.r - 0.572) / 0.051))[..., None]
                im = mix(im, rim, sat((self.r - 0.572) * self.h * 0.5 + 0.5))
                beam = gauss((self.r - 0.634) / 0.064) * gauss((x - 0.32 + 0.091 * u) / 0.15)
                im = glow(im, beam * (0.48 + pulse), rgb(87, 60, 20))
        im *= np.clip(1 - 0.15 * (x * x * 0.82 + y * y), 0.36, 1)[..., None]
        return color(glow(im, self.grain, rgb(1.45, 1.37, 1.27)))


class Optic:
    """Cut glass, Fresnel steps and a narrow luminous slot at the optical axis."""

    def __init__(self, d):
        h, w = d["height"], d["width"]
        y, x = np.mgrid[:h, :w].astype(np.float32)
        self.x = (x - (w - 1) / 2) / (h / 2)
        self.y = (y - (h - 1) / 2) / (h / 2)
        self.rng = np.random.default_rng(402)
        self.g = self.rng.normal(size=(h, w)).astype(np.float32)
        self.glass = field(h, w, self.rng)
        self.px = h / 2

    def render(self, u):
        x, y = self.x, self.y
        sweep = 1.29 - 2.65 * u
        ray = gauss((x - sweep) / 0.17)
        fall = gauss((x - sweep) / 0.72)
        a = abs(y)
        z = abs(np.sin(PI * (a - 0.031) * (0.98 * x * x + 15.74) ** 0.5))
        bend = x - sweep - 0.076 * np.sign(y) * z
        lens = (
            gauss(bend / 0.041)
            + 0.5 * gauss((bend - 0.23) / 0.014)
            + 0.05 * gauss((bend + 0.15) / 0.072)
        )
        glowline = gauss((z - 0.19) / 0.063) + 0.42 * gauss((z - 0.31) / 0.035)
        reflect = 0.275 * z + 0.11 * self.glass + 0.057 * self.g
        metal = gauss((abs(x) - 1.207) / 0.037) + gauss((abs(x) - 1.342) / 0.026)
        img = mix(rgb(4, 13, 19), rgb(32, 65, 81), sat(reflect + 0.4 * gauss((x + 0.45) / 0.51)))
        img = glow(img, 0.43 * metal + glowline * (0.27 + z * 0.42), rgb(74, 101, 118))
        img = glow(
            img,
            (1 - z) ** 2 * (0.17 + 1.12 * fall) * (0.64 + reflect) + 0.27 * glowline * fall,
            rgb(215, 122, 49),
        )
        img = glow(
            img,
            lens * (0.22 + 0.85 * z) * (0.82 + 0.13 * self.glass) * gauss(a / 0.81),
            rgb(270, 160, 81),
        )
        img *= (1 - 0.92 * sat((abs(x) - 1.237) * 23))[..., None]
        img = glow(img, metal * (0.7 + reflect), rgb(60, 50, 32))
        img = mix(img, rgb(25, 20, 16), sat((0.059 - a) * 140))
        img = glow(
            img,
            (0.32 * gauss(a / 0.017) + gauss(a / (1.38 / self.px))) * (0.69 + 0.36 * fall),
            rgb(230, 174, 96),
        )
        img = glow(img, (ray * 0.44 + fall * 0.24) * gauss(y / 0.135), rgb(255, 134, 54))
        img *= sat(1 - 0.21 * x * x - 0.44 * y * y)[..., None]
        return color(glow(img, self.g, rgb(1.77, 1.66, 1.29)))


def build(root, w, only=False):
    h = w * 9 // 16
    d = plan(w, h)
    validate(d, root)
    tools()
    make_dir(root)
    for name in ("art", "plates", "sources"):
        (root / name).mkdir()
    save_json(root / "plan.json", d)
    save_json(
        root / "sources" / "ledger.json",
        {
            "brand": d["brand"],
            "entries": [
                {
                    "type": "procedural",
                    "creator": "demo.py",
                    "use": "fictional technical test",
                    "files": [s["plate"] for s in d["shots"]] + ["art/mark.png", "art/type.png"],
                }
            ],
        },
    )
    guides(d, root / "guides")
    emblem(d, root)
    for i, shot in enumerate(d["shots"]):
        print("plate", shot["id"], flush=True)
        setup = Optic(d) if i == 1 else Coast(d, [0, 0, 1, 2][i])
        n = shot["end"] - shot["start"]
        with encoder(root / shot["plate"], d, crf=12) as write:
            for f in range(n):
                write(setup.render(f / (n - 1)).tobytes())
        del setup
    if only:
        return 0
    from film import main

    status = main(["render", str(root / "plan.json"), "--out", str(root / "cut")])
    if status in (0, 3):
        template = Path(__file__).resolve().parents[1] / "assets" / "studio.html"
        with (root / "index.html").open("xb") as stream:
            stream.write(template.read_bytes())
        print(root / "index.html")
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=960, choices=[640, 960, 1280, 1920])
    parser.add_argument("--plates-only", action="store_true")
    args = parser.parse_args()
    try:
        sys.exit(build(args.out, args.width, args.plates_only))
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
