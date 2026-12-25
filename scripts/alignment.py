"""Fit a white stroke to an uninked plate and remeasure it along its normals."""

from __future__ import annotations

import numpy as np
from design import curve, delta


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def progress(a, b, f):
    u = min(1.0, max(0.0, (f - a) / (b - a - 1)))
    return 0.5 * (u + ease(u))


def samples(path, count=None, trim=0.0):
    length = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    keep = np.r_[True, np.diff(length) > 1e-7]
    n = count if count else max(48, int(length[-1] * 1.3) + 1)
    t = np.linspace(trim, 1 - trim, n) * length[-1]
    return np.column_stack([np.interp(t, length[keep], axis[keep]) for axis in path.T])


def normals(p):
    v = np.gradient(p, axis=0)
    return np.column_stack([v[:, 1], -v[:, 0]]) / np.maximum(
        1e-8, np.linalg.norm(v, axis=1)[:, None]
    )


def smooth(a, radius, axis=1):
    # Symmetric low-pass; never wrap from one end of an open edge to the other.
    b = np.swapaxes(a, axis, -1)
    pad = np.pad(b, [(0, 0)] * (b.ndim - 1) + [(radius, radius)], mode="edge")
    s = np.arange(-radius, radius + 1)
    k = np.exp(-0.5 * (s / max(0.66, radius / 2)) ** 2)
    return np.swapaxes(
        sum(v * pad[..., j : j + b.shape[-1]] for j, v in enumerate(k / k.sum())), -1, axis
    )


def strip(rgb, p, band, mode, mask=None):
    """Read evidence from clean RGB only. Report invalid and ambiguous profiles."""
    u = np.arange(-band - 2, band + 2.01, 0.5)
    q = (p[:, None, :] + normals(p)[:, None, :] * u[None, :, None]).astype(np.float32)
    h, w = rgb.shape[:2]
    x, y = q[..., 0], q[..., 1]
    valid = ((x >= 0) & (y >= 0) & (x < w - 1) & (y < h - 1)).all(axis=1)
    ix, iy = np.clip(x.astype(int), 0, w - 2), np.clip(y.astype(int), 0, h - 2)
    dx, dy = x - ix, y - iy

    def read(i, j):
        v = rgb[i, j].astype(np.float32)
        if mode == "warm":
            return v[..., 0] - v[..., 2]
        return v[..., 0] * 0.213 + v[..., 1] * 0.715 + v[..., 2] * 0.072

    top = read(iy, ix) * (1 - dx) + read(iy, ix + 1) * dx
    base = read(iy + 1, ix) * (1 - dx) + read(iy + 1, ix + 1) * dx
    lum = smooth(top * (1 - dy) + base * dy, 3)
    if mask is not None:
        valid &= mask[iy[:, len(u) // 2], ix[:, len(u) // 2]] < 96
    grad = (lum[:, 6:-2] - lum[:, 2:-6]) * 0.5
    if mode in ("ridge", "groove", "bezel"):
        # A polished rail can be brighter on its flanks than at its center.
        # Estimate the center of the band, or midpoint of two steps in a bezel.
        axis = u[4:-4]
        field = lum[:, 4:-4]
        if mode == "bezel":
            left, right = axis < 0, axis >= 0
            plus = np.minimum(grad[:, left].max(1), grad[:, right].max(1))
            minus = np.minimum(-grad[:, left].min(1), -grad[:, right].min(1))
            sign = np.where(plus > minus, 1, -1)
            edge = grad * sign[:, None]
            centre = (
                axis[left][edge[:, left].argmax(1)] + axis[right][edge[:, right].argmax(1)]
            ) * 0.5
            strength = np.maximum(plus, minus)
        else:
            if mode == "groove":
                field = -field
            base = np.quantile(field, 0.14, axis=1)
            mass = np.maximum(0, field - base[:, None])
            centre = mass @ axis / np.maximum(1.0e-8, mass.sum(1))
            strength = np.minimum(field.max(1) - field[:, 0], field.max(1) - field[:, -1]) * 0.5
        score = np.maximum(0, strength[:, None]) * np.exp(-(((axis - centre[:, None]) / 0.68) ** 2))
        return axis, score, valid
    contrast = lum[:, 4:-4] - 0.5 * (lum[:, :-8] + lum[:, 8:])
    score = {
        "gradient": abs(grad),
        "warm": abs(grad),
        "rising": grad,
        "falling": -grad,
        "bright": contrast,
        "dark": -contrast,
    }[mode]
    return u[4:-4], score, valid


def strongest(u, score):
    idx = score.argmax(axis=1)
    r = np.arange(len(idx))
    weights = np.maximum(0, score) ** 2
    loc = np.abs(np.arange(len(u))[None, :] - idx[:, None]) <= 2
    w = weights * loc
    return (w @ u / np.maximum(w.sum(axis=1), 1.0e-9), score[r, idx])


def measure(rgb, path, pen, mask=None):
    """An independent local peak estimate, with no fitting prior or temporal filter."""
    mode = pen["mode"]
    if mode in ("trajectory", "reflection"):
        return {"mode": mode, "status": "visual", "reason": "inspect trajectory or light axis"}
    p = samples(path, 101, 0.04)
    band = pen.get("window", 8)
    u, score, inside = strip(rgb, p, band, mode, mask)
    dist, strength = strongest(u, score)
    visible = inside & (strength >= 3)
    clipped = visible & (abs(dist) > band - 0.55)
    n = int(visible.sum())
    result = dict(
        mode=mode, status="review", samples=101, measured=n, clipped=int(clipped.sum()), window=band
    )
    if n:
        err = abs(dist[visible])
        median, p90 = np.percentile(err, [50, 90])
        limit = max(0.65, min(rgb.shape[:2]) / 1080.0)
        passed = n >= 75 and median <= limit and p90 <= 2.5 * limit and clipped.sum() <= 2
        result.update(
            median_px=round(float(median), 3),
            p90_px=round(float(p90), 3),
            status="within" if passed else "review",
        )
    return result


class Pen:
    def __init__(self, data):
        self.data = data
        self.a, self.b = data["span"]
        self.ideal = samples(np.array(curve(data["path"]), float))
        self.base = samples(self.ideal, min(160, max(24, len(self.ideal) // 6)))
        self.normal = normals(self.base)
        self.last = None
        self.frames = sorted(
            {self.a + round((self.b - self.a - 1) * x) for x in (0.15, 0.50, 0.85)}
        )

    def path(self, frame, rgb, mask=None):
        data = self.data
        offset = np.asarray(delta(data, frame))
        band = data.get("snap", 0)
        if not band:
            return self.ideal + offset
        # Use spatial continuity, a preference for the planned contour and short temporal memory.
        u, score, good = strip(rgb, self.base + offset, band, data["mode"], mask)
        prior = 0 if self.last is None else self.last[:, None]
        # Normalize each profile without clipping bright peaks into a flat plateau.
        evidence = np.maximum(0.0, score) / np.maximum(6.0, score.max(1, keepdims=True))
        cost = 2 * evidence - 0.33 * (u / band) ** 2 - 0.23 * ((u - prior) / max(2, band / 2)) ** 2
        idx = np.argmax(smooth(cost, 2, axis=0), axis=1)
        neighbors = np.abs(idx[:, None] - np.arange(len(u))) <= 2
        weights = neighbors * evidence**2
        choice = weights @ u / np.maximum(weights.sum(axis=1), 1e-8)
        good &= score.max(axis=1) >= 3
        guess = np.where(good, choice, 0 if self.last is None else self.last)
        move = smooth(guess, 3, axis=0)
        if self.last is not None:
            move = 0.5 * move + 0.5 * self.last
        self.last = move
        return samples(self.base + offset + self.normal * move[:, None], len(self.ideal))
