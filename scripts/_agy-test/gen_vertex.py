"""Generate the slow-pace figure and the 9 reshadow icons on the same route the main
scripts used tonight: Vertex AI generateContent via the user's gcloud OAuth token.
Raw output only (*.raw.png); keying/placing is done separately. Usage:
  python3 gen_vertex.py plank|tortoise|reshadow
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_missing_icons as g  # noqa: E402
import iconkit  # noqa: E402

PROJECT = iconkit.VERTEX_PROJECT
ROOT = iconkit.ICONS
T = ROOT / "_agy-test"

FIGURE = ("Use the attached reference icons ONLY for the figure design and style: the SAME smooth "
          "rounded wooden figure (capsule-shaped limbs, round head, no joints, no pins, no segments), "
          "same maple, satin varnish, warm top-left light, crisp darker edge, side view facing RIGHT, "
          "same figure scale. Flat pure magenta #FF00FF background edge to edge, no shadow, no text, "
          "NO speed lines, nothing else in the image. ")
PLANK = FIGURE + (
    "Pose: the slowest pace. The figure is UPRIGHT but bent forward under a heavy load, trudging "
    "slowly with SHORT steps (both feet near the ground, front foot flat), knees slightly bent, "
    "head down. It carries one big long wooden plank (darker wood #A8743D) across its shoulders, "
    "both hands holding the plank. The pose is plainly about weight and effort, like a worker "
    "carrying lumber.")
TORTOISE = ("Use the attached reference icons ONLY for material and style: smooth rounded forms, "
            "light maple with satin varnish, warm top-left light, crisp darker edge. Subject: a small "
            "friendly wooden tortoise walking slowly, side view facing RIGHT, shell in mid wood "
            "#D9A86C with simple rounded panels, head out. Flat pure magenta #FF00FF background "
            "edge to edge, no shadow, no text, no speed lines, nothing else in the image.")
RESHADOW = ("Redraw the attached icon EXACTLY: same composition, same objects, same colours, same "
            "camera angle, same proportions and framing. Change ONLY the shadows: every shadow, "
            "shading and dark edge must be a NEUTRAL darker shade of the object's own colour "
            "(grey or brown), never magenta, pink or purple. There must be no magenta, pink or "
            "purple anywhere in the drawing. Background: flat pure magenta #FF00FF edge to edge, "
            "with NO shadow cast onto the background. Return ONLY the image.")

RESHADOW_ITEMS = [
    "wood-3d/file/import_toolpaths_file.png", "wood-3d/modeling/offset_model.png",
    "wood-3d/diagrams/thread_shape.png", "wood-3d/diagrams/circular_angle.png",
    "wood-3d/tips/recovery_copy.png", "wood-3d/tips/common_lines.png",
    "wood-3d/tips/tool_database.png",
    "wood-3d-straight/diagrams/depth_keyhole.png", "wood-3d-straight/tips/bigger_bits_first.png",
]


def ref(path: Path, bg=(255, 0, 255, 255), max_dim=384):
    part = g.encode_image_on_bg(path, bg, max_dim=max_dim)
    assert part, path
    return part


def jobs(kind):
    pace_refs = [ref(T / f"pace/{n}_keyed.png") for n in ("walk", "run", "sprint")]
    if kind in ("plank", "tortoise"):
        text = g.SQUARE_STYLE_PROMPT + "\n\n" + (PLANK if kind == "plank" else TORTOISE)
        yield (T / f"pace/{kind}.raw.png", "1:1", [{"text": text}, *pace_refs])
    else:
        from PIL import Image
        for rel in RESHADOW_ITEMS:
            src = ROOT / rel
            w, h = Image.open(src).size
            straight = rel.startswith("wood-3d-straight")
            style = {(True, False): g.SQUARE_STYLE_PROMPT, (False, False): g.WIDE_STYLE_PROMPT,
                     (True, True): g.SQUARE_STRAIGHT_STYLE_PROMPT,
                     (False, True): g.WIDE_STRAIGHT_STYLE_PROMPT}[(w == h, straight)]
            # reference on white so the model sees the drawing, not magenta-on-magenta
            parts = [{"text": style + "\n\n" + RESHADOW},
                     ref(src, bg=(255, 255, 255, 255), max_dim=768)]
            yield (T / "reshadow" / (rel[:-4] + ".raw.png"), "1:1" if w == h else "16:9", parts)


def run(job, tp):
    dst, aspect, parts = job
    raw = g.call_gemini_image(None, g.DEFAULT_MODEL, {"aspect_ratio": aspect, "save_as": str(dst)},
                              parts, vertex_project=PROJECT, token_provider=tp)
    iconkit.write_atomic(dst, raw)
    return dst


if __name__ == "__main__":
    tp = g.VertexTokenProvider()
    tp.get()
    with ThreadPoolExecutor(4) as ex:
        for f in ex.map(lambda j: run(j, tp), list(jobs(sys.argv[1]))):
            print("saved", f.relative_to(T), flush=True)
