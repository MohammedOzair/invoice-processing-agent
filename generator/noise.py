"""Scan/photo degradation. Pure function of (clean image, level, rng) -> (noisy image, params).

Order is physical: lighting on the paper (shadow), paper placement (rotation),
optics (blur), sensor (pixel noise), then storage (JPEG). Params are returned so
build.py can log them to meta/{id}.json and eval can slice errors by them.
"""

from __future__ import annotations

import io
import math
import random
from typing import Literal

import numpy as np
from PIL import Image, ImageFilter

NoiseLevel = Literal["none", "light", "heavy"]

LEVELS: dict[str, dict] = {
    "light": dict(
        max_rot=1.0, blur=(0.0, 0.6), jpeg=(70, 92), shadow_p=0.3, shadow=(0.05, 0.15), sigma=(0.0, 3.0),
        contrast=(0.92, 1.0),
    ),
    "heavy": dict(
        max_rot=4.0, blur=(0.6, 1.5), jpeg=(30, 60), shadow_p=0.85, shadow=(0.15, 0.4), sigma=(3.0, 9.0),
        contrast=(0.75, 0.92),
    ),
}


def _shadow(arr: np.ndarray, strength: float, angle: float) -> np.ndarray:
    """Darken one side of the page with a smooth gradient (hand/phone shadow)."""
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx / w * math.cos(angle) + yy / h * math.sin(angle)
    proj = (proj - proj.min()) / (proj.max() - proj.min() + 1e-6)
    mask = 1.0 - strength * proj**2
    return arr * mask[..., None]


def apply_noise(img: Image.Image, level: NoiseLevel, rng: random.Random) -> tuple[Image.Image, dict]:
    if level == "none":
        return img.copy(), {"level": "none"}

    cfg = LEVELS[level]
    params: dict = {"level": level}
    np_rng = np.random.default_rng(rng.getrandbits(32))
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)

    # contrast / exposure: pull toward a grey midpoint
    c = rng.uniform(*cfg["contrast"])
    arr = (arr - 128.0) * c + 128.0 + rng.uniform(-8, 4)
    params["contrast"] = round(c, 3)

    if rng.random() < cfg["shadow_p"]:
        s, a = rng.uniform(*cfg["shadow"]), rng.uniform(0, 2 * math.pi)
        arr = _shadow(arr, s, a)
        params["shadow"] = {"strength": round(s, 3), "angle": round(a, 3)}

    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    rot = rng.uniform(-cfg["max_rot"], cfg["max_rot"])
    bed = rng.randint(190, 235)  # scanner bed / desk colour shows in the corners
    out = out.rotate(rot, resample=Image.BICUBIC, expand=True, fillcolor=(bed, bed, bed))
    params["rotation_deg"] = round(rot, 3)

    blur = rng.uniform(*cfg["blur"])
    if blur > 0.05:
        out = out.filter(ImageFilter.GaussianBlur(blur))
    params["blur_radius"] = round(blur, 3)

    sigma = rng.uniform(*cfg["sigma"])
    if sigma > 0.1:
        a = np.asarray(out, dtype=np.float32) + np_rng.normal(0, sigma, size=(out.height, out.width, 1))
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    params["pixel_sigma"] = round(sigma, 3)

    q = rng.randint(*cfg["jpeg"])
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=q)
    buf.seek(0)
    out = Image.open(buf).convert("RGB")
    params["jpeg_quality"] = q

    return out, params
