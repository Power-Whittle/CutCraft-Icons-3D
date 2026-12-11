"""Build the single straight-on "3D Icons" theme.

  python3 gen_3d.py gen     # generate raw straight-on versions (resume-safe) -> _3d-flat-forward/raw/
  python3 gen_3d.py key     # key raw + copy wood-3d-straight-clean -> 3d-icons/

Route: Vertex AI generateContent (gemini-3.1-flash-image) with the user's gcloud OAuth token,
the same route generate_missing_icons.py --vertex-project used. Tokens are never printed.
"""
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_missing_icons as g  # noqa: E402
import iconkit  # noqa: E402

PROJECT = iconkit.VERTEX_PROJECT
ROOT = iconkit.ICONS
ROT, STRAIGHT_CLEAN = ROOT / "wood-3d", ROOT / "wood-3d-straight-clean"
RAW, OUT = ROOT / "_3d-flat-forward/raw", ROOT / "3d-icons"
APP_PACE = iconkit.APP_ICONS / "view"
# the rounds of fixed pictures, each laid over the raw ones and the rounds before it
FIX_ROUNDS = [ROOT / "_3d-flat-forward" / r for r in ("fix", "fix2", "fix3")]
PACE = ["crawl", "walk", "run", "sprint"]

STYLE = """\
Cut Craft "3D Icons" style, STRICTLY STRAIGHT-ON FRONT VIEW (dead-on orthographic front elevation, \
0-degree rotation, square to the camera: NO three-quarter angle, NO isometric tilt, NO rotated \
perspective). Flat pure magenta (#FF00FF) background edge to edge (no gradient, no shadow on the \
magenta, no checkerboard), centred, filling about {fill} of a {canvas} canvas with an even empty margin. \
Soft, rounded 3D forms with gentle pillowed bevels and a smooth satin finish. One warm key light from \
the TOP LEFT: highlights on top-left bevels, gentle shading toward the bottom right. No floor or drop \
shadow onto the background. All shading is a darker shade of each part's own colour, never magenta, \
pink or purple. Every shape has a crisp darker edge (a slightly darker shade of its own colour, about \
1/16 of the canvas wide), so the icon reads on both light grey and near-black toolbars. Bold, simple \
silhouette; few parts; thick strokes; no fine lines, no tiny text, no noise, no photo realism. Colours \
only from the Cut Craft palette: tan (#F2D3A2 light, #D9A86C mid, #A8743D dark), accent blue #2F6FD6 \
for drawn lines, shapes and selection, toolpath green #23985A for cutting paths, action orange #F28C1E \
for arrows and active marks, red #D64541 only for delete/stop/laser, grey #8E99A6 for switched-off \
states, white #FFFFFF for paper and symbols on discs."""

CONVERT = ("The FIRST attached image shows WHAT to draw: redraw that same object or scene with the same "
           "parts, same colours and the same meaning, but as a STRICTLY STRAIGHT-ON front view (no "
           "three-quarter rotation, no tilt). The OTHER attached images are style references only "
           "(finish, light, edge, scale); do not copy their subjects. Return ONLY the image.")

PACE_TEXT = {
    "crawl": "a person crawling on hands and knees, exactly the pose of the reference pictogram, NO speed lines",
    "walk": "a person walking upright, exactly the pose of the reference pictogram, exactly ONE single short straight horizontal orange speed line behind the figure and NO other lines or motion marks anywhere",
    "run": "a person running, exactly the pose of the reference pictogram, exactly TWO straight horizontal orange speed lines behind the figure (two, not three or four, no curved lines) and NO other motion marks",
    "sprint": "a person sprinting with a strong forward lean, exactly the pose of the reference pictogram, exactly 3 long orange speed lines behind",
}
PACE_PROMPT = ("The FIRST attached image is a flat pictogram: redraw it as a simple 3D PICTOGRAM figure "
               "with exactly the same pose and silhouette: {what}. The figure is a plain pictogram (round "
               "head, smooth limbs of even thickness), NOT an artist's mannequin, no joints, no face, no "
               "clothes, in light tan #F2D3A2 with a darker tan edge; speed lines in orange #F28C1E. Side "
               "view facing RIGHT. Same figure size and ground line in every pace icon. The OTHER attached "
               "images are style references only. Return ONLY the image.")

SQ_REFS = ["modeling/generate_border.png", "view/split_picture_in_picture.png", "toolpaths/rotary_details_toolpath.png"]
WIDE_REFS = ["tips/undo.png", "diagrams/depth_pocket.png", "tips/keyboard.png"]


def ref(p: Path, bg, max_dim):
    part = g.encode_image_on_bg(p, bg, max_dim=max_dim)
    assert part, p
    return part


def todo():
    have = {p.relative_to(STRAIGHT_CLEAN) for p in STRAIGHT_CLEAN.rglob("*.png")}
    rot = sorted(p.relative_to(ROT) for p in ROT.rglob("*.png"))
    # files reserved for the parallel agy writer (never written by this script)
    part = Path(__file__).with_name("agy_partition.txt")
    agy = {Path(l) for l in part.read_text().split()} if part.is_file() else set()
    items = [r for r in rot if r not in have and not r.name.startswith("pace_") and r not in agy]
    return items + [Path(f"view/pace_{n}.png") for n in PACE]


def job(rel: Path):
    if rel.name.startswith("pace_"):
        n = rel.stem[5:]
        size = (1024, 1024)
        text = STYLE.format(fill="80%", canvas="square") + "\n\n" + PACE_PROMPT.format(what=PACE_TEXT[n])
        what = ref(APP_PACE / rel.name, (128, 128, 128, 255), 384)
    else:
        size = Image.open(ROT / rel).size
        sq = size[0] == size[1]
        text = STYLE.format(fill="80%" if sq else "85%", canvas="square" if sq else "wide 16:9") + "\n\n" + CONVERT
        what = ref(ROT / rel, (255, 255, 255, 255), 640)
    refs = [ref(STRAIGHT_CLEAN / r, (255, 0, 255, 255), 256) for r in (SQ_REFS if size[0] == size[1] else WIDE_REFS)]
    return [{"text": text}, what, *refs], "1:1" if size[0] == size[1] else "16:9"


lock = threading.Lock()
done = [0]


def run(rel: Path, tp, total):
    dst = RAW / rel
    if iconkit.is_done(dst):
        return rel, "skip"
    parts, aspect = job(rel)
    err = None
    for attempt in range(2):  # retry a failed icon once
        try:
            raw = g.call_gemini_image(None, g.DEFAULT_MODEL, {"aspect_ratio": aspect, "save_as": str(rel)},
                                      parts, vertex_project=PROJECT, token_provider=tp)
            iconkit.write_atomic(dst, raw)
            err = None
            break
        except Exception as e:  # noqa: BLE001
            err = str(e).split("\n")[0][:200]
            time.sleep(10)
    with lock:
        done[0] += 1
        if done[0] % 25 == 0:
            print(f"progress {done[0]}/{total}", flush=True)
    return rel, err or "ok"


def gen():
    items = todo()
    tp = g.VertexTokenProvider()
    tp.get()
    fails = []
    with ThreadPoolExecutor(4) as ex:
        for rel, st in ex.map(lambda r: run(r, tp, len(items)), items):
            if st not in ("ok", "skip"):
                fails.append(f"{rel}: {st}")
    print(f"DONE {len(items)} items, {len(fails)} failed", flush=True)
    for f in fails:
        print("FAIL", f, flush=True)


def key(out: Path = OUT):
    """3d-icons built again: the straight-clean set, each raw picture keyed over it, then each
    round of fixes keyed over those in turn, so the last fix of a picture is the one kept."""
    import shutil
    from keyer2 import fit_one, fit_shared, key as k
    for p in STRAIGHT_CLEAN.rglob("*.png"):
        d = out / p.relative_to(STRAIGHT_CLEAN)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, d)
    pace = {}
    n = 0
    for src in [RAW, *FIX_ROUNDS]:
        for raw in sorted(src.rglob("*.png")):
            rel = raw.relative_to(src)
            if rel.name.startswith("pace_"):
                pace[rel.stem[5:]] = k(raw.read_bytes())
                continue
            size = Image.open(ROT / rel).size
            im = fit_one(k(raw.read_bytes(), square=size[0] == size[1]), size)
            iconkit.save_atomic(im, out / rel)
            n += 1
    if len(pace) == 4:
        for name, im in fit_shared(pace).items():
            iconkit.save_atomic(im, out / f"view/pace_{name}.png")
    print(f"keyed {n} + pace {len(pace)}; 3d-icons now {sum(1 for _ in out.rglob('*.png'))} PNGs")


if __name__ == "__main__":
    {"gen": gen, "key": key}[sys.argv[1]]()
