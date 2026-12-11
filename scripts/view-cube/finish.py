"""Key raw icons -> keyed/<style>/<name>.png (1024 RGBA) and build contact_sheet.png."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
sys.path.insert(0, str(D.parent / "_agy-test"))
import iconkit  # noqa: E402
import keyer2  # noqa: E402
from jobs import GLYPHS  # noqa: E402

RAW, KEY = D / "raw", D / "keyed"
DARK, LIGHT = (31, 31, 31, 255), (235, 235, 235, 255)
SMALL = (48, 24, 16)


def key_all():
    for style in ("flat", "3d"):
        for n in GLYPHS:
            src, dst = RAW / style / f"{n}.png", KEY / style / f"{n}.png"
            if iconkit.is_done(src):
                iconkit.save_atomic(keyer2.fit_one(keyer2.key(src.read_bytes()), (1024, 1024)), dst)


def cell(im, size, bg):
    c = Image.new("RGBA", (size, size), bg)
    c.alpha_composite(im.resize((size, size), Image.LANCZOS))
    return c


def sheet():
    pad, lab = 24, 40
    col = 1024 + pad
    small_h = (48 + 24 + 16) * 5 + pad * 4  # 1x + 4x zoom of each size
    rows = []  # (label, [images])
    for style in ("flat", "3d"):
        rows.append((style, [KEY / style / f"{n}.png" for n in GLYPHS]))
    concepts = sorted(RAW.glob("concept-*.png"))
    W = pad + col * max(len(GLYPHS), len(concepts))
    H = lab + (1024 + pad + lab) * len(concepts and [1] or []) + \
        sum(lab + 2 * (1024 + pad) + 2 * (small_h + pad) for _ in rows) + pad
    out = Image.new("RGBA", (W, H), (90, 90, 90, 255))
    d = ImageDraw.Draw(out)
    y = pad
    if concepts:
        d.text((pad, y), "concepts: " + "  |  ".join(p.stem for p in concepts), fill="white", font_size=28)
        y += lab
        for i, p in enumerate(concepts):
            out.alpha_composite(Image.open(p).convert("RGBA").resize((1024, 1024)), (pad + i * col, y))
        y += 1024 + pad
    for style, paths in rows:
        d.text((pad, y), f"{style}: " + "  |  ".join(p.stem for p in paths), fill="white", font_size=28)
        y += lab
        for bg in (DARK, LIGHT):
            for i, p in enumerate(paths):
                if p.is_file():
                    out.alpha_composite(cell(Image.open(p), 1024, bg), (pad + i * col, y))
            y += 1024 + pad
        for bg in (DARK, LIGHT):
            for i, p in enumerate(paths):
                if not p.is_file():
                    continue
                x, yy = pad + i * col, y
                for s in SMALL:
                    c = cell(Image.open(p), s, bg)
                    out.alpha_composite(c, (x, yy))
                    out.alpha_composite(c.resize((s * 4, s * 4), Image.NEAREST), (x + s + pad, yy))
                    yy += s * 4 + pad
            y += small_h + pad
    out.save(D / "contact_sheet.png")
    out.resize((W // 4, H // 4), Image.LANCZOS).save(D / "contact_sheet_preview.png")


if __name__ == "__main__":
    key_all()
    sheet()
