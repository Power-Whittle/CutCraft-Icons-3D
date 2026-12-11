import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from generate_missing_icons import key_out_magenta  # noqa: E402

d = Path(__file__).resolve().parent / "pace"
names = ["crawl", "walk", "run", "sprint"]
keyed = {}
for n in names:
    dst = d / f"{n}_keyed.png"
    key_out_magenta((d / f"{n}.png").read_bytes(), dst, target_size=(1024, 1024))
    keyed[n] = Image.open(dst)

sizes, pad = [1024, 48, 24], 32
col_w = 1024 + pad
row_h = sum(sizes) + pad * (len(sizes) + 1)
sheet = Image.new("RGBA", (col_w * len(names) + pad, row_h * 2), (0, 0, 0, 255))
for bi, bg in enumerate([(0xEC,) * 3, (0x28,) * 3]):
    ImageDraw.Draw(sheet).rectangle([0, bi * row_h, sheet.width, (bi + 1) * row_h], fill=bg + (255,))
    for ci, n in enumerate(names):
        y = bi * row_h + pad
        for s in sizes:
            icon = keyed[n].resize((s, s), Image.LANCZOS)
            sheet.alpha_composite(icon, (pad + ci * col_w + (1024 - s) // 2, y))
            y += s + pad
sheet.save(d / "sheet.png")
print("ok", sheet.size)
