from pathlib import Path
from PIL import Image, ImageDraw
from keyer2 import key, fit_shared, rim_score

d = Path(__file__).resolve().parent / "pace"
names = ["crawl", "walk", "run", "sprint"]
icons = fit_shared({n: key((d / f"{n}.png").read_bytes()) for n in names})
for n, im in icons.items():
    im.save(d / f"{n}_keyed.png")
    print(n, "rim", rim_score(im))

sizes, pad = [1024, 48, 24], 32
col_w, row_h = 1024 + pad, sum(sizes) + pad * 4
sheet = Image.new("RGBA", (col_w * 4 + pad, row_h * 2))
strip = Image.new("RGBA", (4 * 60 + 8, 2 * 88))
for bi, bg in enumerate([(0xEC,) * 3 + (255,), (0x28,) * 3 + (255,)]):
    ImageDraw.Draw(sheet).rectangle([0, bi * row_h, sheet.width, (bi + 1) * row_h], fill=bg)
    ImageDraw.Draw(strip).rectangle([0, bi * 88, strip.width, bi * 88 + 88], fill=bg)
    for ci, n in enumerate(names):
        y = bi * row_h + pad
        for s in sizes:
            sheet.alpha_composite(icons[n].resize((s, s), Image.LANCZOS), (pad + ci * col_w + (1024 - s) // 2, y))
            y += s + pad
        strip.alpha_composite(icons[n].resize((48, 48), Image.LANCZOS), (8 + ci * 60, bi * 88 + 4))
        strip.alpha_composite(icons[n].resize((24, 24), Image.LANCZOS), (8 + ci * 60 + 12, bi * 88 + 58))
sheet.save(d / "sheet.png")
strip.resize((strip.width * 3, strip.height * 3), Image.NEAREST).save(d / "small_sizes_x3.png")
print("ok", sheet.size)
