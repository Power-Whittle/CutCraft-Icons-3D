"""Defringe COPIES of wood-3d and wood-3d-straight into *-clean (originals untouched)."""
import shutil, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
from keyer2 import defringe, rim_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iconkit  # noqa: E402

root = iconkit.ICONS

def one(args):
    src, dst = args
    im = Image.open(src)
    if im.mode not in ("RGBA", "LA", "P") and "transparency" not in im.info:
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
        return (str(src), 0, 0, 0.0, "no alpha, copied")
    im = im.convert("RGBA")
    out = defringe(im)
    dst.parent.mkdir(parents=True, exist_ok=True)
    iconkit.save_atomic(out, dst)
    a0 = np.asarray(im)[..., 3].astype(np.float64).sum()
    a1 = np.asarray(out)[..., 3].astype(np.float64).sum()
    lost = 100 * (a0 - a1) / a0 if a0 else 0.0
    return (str(src), rim_score(im)[0], rim_score(out)[0], lost, "")

def clean(root: Path, names: list[str]) -> dict[str, int]:
    """Each set in `names` under `root` defringed into its -clean copy; how many PNGs each had."""
    done = {}
    for name in names:
        s, d = root / name, root / f"{name}-clean"
        jobs = []
        for f in s.rglob("*"):
            if f.is_file():
                t = d / f.relative_to(s)
                if f.suffix.lower() == ".png":
                    jobs.append((f, t))
                else:
                    t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t)
        with ProcessPoolExecutor(4) as ex:
            res = list(ex.map(one, jobs))
        done[name] = len(res)
        if not res:
            print(f"{name}: no PNGs in {s}")
            continue
        before = sum(r[1] for r in res); after = sum(r[2] for r in res)
        print(f"{name}: {len(res)} PNGs, rim pixels {before} -> {after}")
        for r in sorted(res, key=lambda r: -r[3]):
            if r[3] > 2 or r[4]:
                print(f"   {r[3]:5.2f}% area lost  {Path(r[0]).relative_to(s)} {r[4]}")
        print("   max loss %.2f%%, median %.2f%%" % (max(r[3] for r in res), float(np.median([r[3] for r in res]))))
    return done


if __name__ == "__main__":
    clean(root, ["wood-3d", "wood-3d-straight"])
