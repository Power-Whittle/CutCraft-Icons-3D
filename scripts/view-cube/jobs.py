"""View-cube graphics job list. One list, two routes:
  python3 jobs.py agy [names...]     -> print an agy prompt for undone items
  python3 jobs.py vertex [names...]  -> generate undone items on the paid Vertex route
Raw output goes to raw/<name>.png (never overwritten)."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
import iconkit  # noqa: E402
RAW, REFS = D / "raw", D / "refs"

CUBE = """A navigation "view cube" widget in the top-right corner of a 3D CAD viewport, dark UI \
(flat #1f1f1f background filling the whole image). The cube is a light-to-mid grey dice whose 12 \
edges are cut by wide 45-degree chamfers and whose 8 corners are small triangular chamfers. Each \
main face has its name printed in simple sans-serif capitals: TOP, FRONT, RIGHT (and LEFT, BACK, \
BOTTOM on hidden faces). One chamfer is hovered and lit blue #2a73c0. Around the cube: a small \
rounded-square Home button (solid house with a door) top-left; two ROUND buttons top-right, each \
with a three-quarter-circle arrow (turn view 90 degrees clockwise / anticlockwise). Bottom-left a \
small axis triad: X red rgb(230,60,60), Y green rgb(50,170,70), Z blue rgb(40,130,235), each \
labelled. Original design: must NOT imitate any existing CAD product's view cube look or branding. \
No other text, no logos, no watermark."""
HEADON = """ VIEW: looking dead-on at the FRONT face (orthographic, the cube appears as a square with \
the chamfers as thin bevel strips round it, FRONT label centred). Also show four small ROUND \
buttons with solid triangles (pointing up, down, left, right), one centred on each side of the cube."""
ISO = " VIEW: isometric, TOP, FRONT and RIGHT faces visible. No triangle nudge buttons in this view."
STYLES = {
    "a": "STYLE: clean flat vector UI, crisp solid fills, subtle 1px outlines, no gradients.",
    "b": "STYLE: soft modern 3D, gentle shading and ambient occlusion on the cube, buttons as soft "
         "translucent dark-grey glass discs with white glyphs.",
    "c": "STYLE: minimal outline / line-art, cube drawn as light grey outlines with very faint face "
         "fills, buttons as thin-ring outlines, blue only on the hovered chamfer.",
}

GLYPHS = {
    "view-home": "a house (pitched roof, solid body) with a door in the middle",
    "view-turn-left": "an arrow curving ANTICLOCKWISE three-quarters of the way round a small solid "
                      "square in the centre (the square is the view being turned), arrowhead at the end. "
                      "It must NOT look like an Undo arrow: the square in the middle is essential",
    "view-turn-right": "an arrow curving CLOCKWISE three-quarters of the way round a small solid square "
                       "in the centre (the square is the view being turned), arrowhead at the end. "
                       "It must NOT look like a Redo arrow: the square in the middle is essential",
    "view-nudge-up": "a single solid equilateral triangle pointing UP, nothing else",
    "view-nudge-down": "a single solid equilateral triangle pointing DOWN, nothing else",
    "view-nudge-left": "a single solid equilateral triangle pointing LEFT, nothing else",
    "view-nudge-right": "a single solid equilateral triangle pointing RIGHT, nothing else",
}
FLAT = """Flat app toolbar icon matching the attached reference icons exactly in style: thick rounded \
strokes in medium blue (#4A7CC9 family) with white fills, orange (#F28C1E) only for an arrow or \
active mark, no gradients, no shadows, no 3D, no text. Flat pure magenta #FF00FF background edge to \
edge (no gradient, no shadow). Centred, filling about 80% of a square canvas. Subject: """
THREE_D = """App icon in the "3D Icons" theme matching the attached reference icons exactly in style: \
STRICTLY STRAIGHT-ON front view (no tilt, no three-quarter angle), soft rounded pillowed 3D forms, \
light maple wood and glossy blue #2F6FD6 / orange #F28C1E enamel, warm light from the top left, crisp \
darker edge of each part's own colour. Flat pure magenta #FF00FF background edge to edge, no shadow \
on the background, no magenta or pink in the drawing, no text. Centred, filling about 80% of a \
square canvas. Subject: """

JOBS = {}  # name -> (prompt, [refs])
for s, txt in STYLES.items():
    JOBS[f"concept-{s}-iso"] = (CUBE + ISO + " " + txt, [])
    JOBS[f"concept-{s}-front"] = (CUBE + HEADON + " " + txt, [])
for g, txt in GLYPHS.items():
    JOBS[f"flat/{g}"] = (FLAT + txt + ".", [REFS / f"flat_{n}.png" for n in ("zoom_to_job", "pan", "add")])
    JOBS[f"3d/{g}"] = (THREE_D + txt + ".", [REFS / f"3d_{n}.png" for n in ("3d_view", "pan", "add")])


def todo(names):
    return [n for n in (names or JOBS) if not iconkit.is_done(RAW / f"{n}.png")]


def agy_prompt(names):
    items = "\n".join(
        f"{i}. Save as PNG: {RAW / n}.png\n   Reference images: {', '.join(map(str, JOBS[n][1])) or 'none'}\n"
        f"   Prompt: {JOBS[n][0]}" for i, n in enumerate(todo(names), 1))
    return ("Generate these images with your image generator, one image per item, 1:1 square, 1024 px. "
            "Pass the listed reference images (style only, do not copy their subjects) to the generator. "
            "Save each as a PNG at exactly the path given (create folders). Never write any other file, "
            "never overwrite an existing file.\n\n" + items +
            "\n\nReply with the list of saved paths, and say which (if any) failed.")


def vertex(names):
    sys.path.insert(0, str(D.parent))
    import generate_missing_icons as g
    tp = g.VertexTokenProvider()
    tp.get()

    def run(n):
        prompt, refs = JOBS[n]
        parts = [{"text": prompt}] + [g.encode_image_on_bg(r, (255, 0, 255, 255), max_dim=384) for r in refs]
        dst = RAW / f"{n}.png"
        raw = g.call_gemini_image(None, g.DEFAULT_MODEL, {"aspect_ratio": "1:1", "save_as": str(dst)},
                                  parts, vertex_project=iconkit.VERTEX_PROJECT, token_provider=tp)
        iconkit.write_atomic(dst, raw)
        return n

    with ThreadPoolExecutor(4) as ex:
        for n in ex.map(run, todo(names)):
            print("saved", n, flush=True)


if __name__ == "__main__":
    {"agy": lambda a: print(agy_prompt(a)), "vertex": vertex}[sys.argv[1]](sys.argv[2:])
