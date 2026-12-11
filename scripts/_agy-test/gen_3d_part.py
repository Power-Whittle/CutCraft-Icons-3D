"""Vertex pass over agy_partition.txt leftovers (the main gen run excluded these, so no overlap)."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gen_3d as m
import iconkit
items = [Path(l) for l in open(Path(__file__).with_name("agy_partition.txt")).read().split()]
items = [r for r in items if not iconkit.is_done(m.RAW / r)]
tp = m.g.VertexTokenProvider(); tp.get()
fails = []
with ThreadPoolExecutor(2) as ex:
    for rel, st in ex.map(lambda r: m.run(r, tp, len(items)), items):
        if st not in ("ok", "skip"):
            fails.append(f"{rel}: {st}")
print(f"DONE part {len(items)} items, {len(fails)} failed", flush=True)
for f in fails:
    print("FAIL", f, flush=True)
