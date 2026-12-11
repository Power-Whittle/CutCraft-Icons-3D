"""Vertex pass for the measurement-picture fixes (agy quota exhausted)."""
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import fixes as f
import gen_vertex as v

BASE = f.prompt([]).split("ITEMS:")[0]

def job(rel):
    w, h = Image.open(f.APP / rel).size
    sty = f.STY / ("diagrams/depth_inlay.png" if w != h else "modeling/generate_border.png")
    text = (BASE.replace("Redraw 0 Cut Craft icons with your image generator, one image per item, and save each as a PNG at exactly the given path (create folders). Never write any other file.", "Redraw this Cut Craft icon.")
            .replace("Pass the EXACT reference and the style reference to the image generator as reference images", "The FIRST attached image is the EXACT reference and the SECOND is the style reference")
            + f"\nWhat was wrong last time: {f.FAILS[rel]}. Return ONLY the image.")
    parts = [{"text": text}, v.ref(f.APP / rel, bg=(200, 200, 200, 255), max_dim=768), v.ref(sty, max_dim=384)]
    return (f.FIX / rel, "1:1" if w == h else "16:9", parts)

if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["round3"]:
        f.FAILS.update(f.FAILS3); f.FIX = f.FIX.parent / "fix3"
        todo = [r for r in f.FAILS3 if not v.iconkit.is_done(f.FIX / r)]
    elif sys.argv[1:] == ["round2"]:
        f.FAILS.update(f.FAILS2); f.FIX = f.FIX.parent / "fix2"
        todo = [r for r in f.FAILS2 if not v.iconkit.is_done(f.FIX / r)]
    else:
        todo = [r for r in f.FAILS if not v.iconkit.is_done(f.FIX / r)]
    tp = v.g.VertexTokenProvider(); tp.get()
    with ThreadPoolExecutor(2) as ex:
        for out in ex.map(lambda r: v.run(job(r), tp), todo):
            print("saved", out, flush=True)
