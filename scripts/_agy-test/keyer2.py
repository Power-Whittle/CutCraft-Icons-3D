"""Improved magenta keyer for the _agy-test experiments (copy; generate_missing_icons.py untouched).

key(raw) = same alpha ramp as key_out_magenta, then defringe():
  - despill: where R and B both exceed G on non-opaque pixels, pull both down by min(R,B)-G
  - erode alpha by 1 px (3x3 min filter) at 1024, before any downscale
fit_shared() crops every icon with ONE box (union of all bboxes) so scale and baseline match.
"""
import io
import numpy as np
from PIL import Image, ImageFilter


def alpha_key(raw_bytes: bytes, square: bool = True) -> Image.Image:
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    if square and im.size != (1024, 1024):
        im = im.resize((1024, 1024), Image.LANCZOS)
    a = np.array(im, dtype=np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    corners = np.concatenate([a[:8, :8, :3].reshape(-1, 3), a[:8, -8:, :3].reshape(-1, 3),
                              a[-8:, :8, :3].reshape(-1, 3), a[-8:, -8:, :3].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    dist = np.minimum(np.linalg.norm(a[..., :3] - bg, axis=2),
                      np.sqrt((255 - r) ** 2 + g ** 2 + (255 - b) ** 2))
    a[..., 3] = np.clip((dist - 55.0) / 50.0, 0, 1) * 255
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def defringe(im: Image.Image, erode: int = 1, band: int = 3) -> Image.Image:
    a = np.array(im.convert("RGBA"), dtype=np.float32)
    if erode:
        al = Image.fromarray(a[..., 3].astype(np.uint8)).filter(ImageFilter.MinFilter(2 * erode + 1))
        a[..., 3] = np.array(al, dtype=np.float32)
    # despill every non-opaque pixel plus a `band`-px strip of opaque pixels inside the edge,
    # where Gemini blends the dark outline with the magenta background (maroon/purple outline)
    near = Image.fromarray(a[..., 3].astype(np.uint8)).filter(ImageFilter.MinFilter(2 * band + 1))
    edge = np.array(near) < 255
    spill = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]
    m = edge & (spill > 0)
    a[m, 0] -= spill[m]
    a[m, 2] -= spill[m]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def key(raw_bytes: bytes, square: bool = True) -> Image.Image:
    return defringe(alpha_key(raw_bytes, square))


def fit_one(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Crop to the drawing and fit it into `size` (same margins as key_out_magenta)."""
    tw, th = size
    c = im.crop(im.getbbox())
    m = 0.08 if tw == th else 0.06
    s = min(tw * (1 - 2 * m) / c.width, th * (1 - 2 * m) / c.height)
    c = c.resize((round(c.width * s), round(c.height * s)), Image.LANCZOS)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(c, ((tw - c.width) // 2, (th - c.height) // 2))
    return out


def fit_shared(icons: dict, size: int = 1024, margin: float = 0.08) -> dict:
    boxes = [im.getbbox() for im in icons.values()]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    cw, ch = box[2] - box[0], box[3] - box[1]
    inner = round(size * (1 - 2 * margin))
    s = inner / max(cw, ch)
    nw, nh = round(cw * s), round(ch * s)
    out = {}
    for n, im in icons.items():
        c = im.crop(box).resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        canvas.alpha_composite(c, ((size - nw) // 2, (size - nh) // 2))
        out[n] = canvas
    return out


def rim_score(im: Image.Image) -> tuple[int, float]:
    """(number of semi-transparent pixels with magenta spill > 10, mean spill on them)."""
    a = np.array(im.convert("RGBA"), dtype=np.float32)
    edge = (a[..., 3] >= 16) & (a[..., 3] < 255)  # alpha<16 is invisible rounding noise
    spill = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]
    m = edge & (spill > 10)
    return int(m.sum()), float(spill[m].mean()) if m.any() else 0.0


if __name__ == "__main__":
    # self-check: a magenta-fringed edge pixel loses its spill; opaque pixels untouched
    t = np.zeros((5, 5, 4), np.uint8)
    t[...] = (200, 150, 100, 255)
    t[0, 0] = (200, 60, 180, 128)
    out = np.array(defringe(Image.fromarray(t, "RGBA"), erode=0, band=0))
    assert tuple(out[0, 0, :3]) == (80, 60, 60), out[0, 0]
    assert tuple(out[2, 2]) == (200, 150, 100, 255)
    print("keyer2 self-check ok")
