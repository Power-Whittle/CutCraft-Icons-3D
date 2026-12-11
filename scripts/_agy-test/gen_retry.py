"""Second pass for the 3 reshadow icons that kept magenta or drifted."""
from concurrent.futures import ThreadPoolExecutor
import gen_vertex as v
extra = {
    "wood-3d/file/import_toolpaths_file.png": "The zigzag toolpath must stay SOLID GREEN enamel (#23985A) exactly like the reference, not wood. Its drop shadow is neutral dark grey.",
    "wood-3d/diagrams/thread_shape.png": "Draw NO floor shadow at all: nothing under or to the left of the block. Only the block, the arrows and the orange tab.",
    "wood-3d/diagrams/circular_angle.png": "The blue squares have NO drop shadow and no purple edge at all; their darker edge is dark blue (#1F4E9C).",
}
v.RESHADOW_ITEMS = list(extra)
v.RESHADOW = v.RESHADOW + " "  # base text kept
jobs = []
for dst, aspect, parts in v.jobs("reshadow"):
    rel = next(k for k in extra if k[:-4] in str(dst))
    parts[0]["text"] += "\n\n" + extra[rel]
    jobs.append((dst, aspect, parts))
tp = v.g.VertexTokenProvider(); tp.get()
with ThreadPoolExecutor(3) as ex:
    for f in ex.map(lambda j: v.run(j, tp), jobs):
        print("saved", f.relative_to(v.T), flush=True)
