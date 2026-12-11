"""Print an agy prompt for the next N undone files of agy_partition.txt (never touches Vertex's files)."""
import sys
from pathlib import Path
from PIL import Image
import gen_3d as m
import iconkit
n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
todo = [Path(l) for l in open(Path(__file__).with_name("agy_partition.txt")).read().split()]
todo = [r for r in todo if not iconkit.is_done(m.RAW / r)][:n]
lines = []
for i, r in enumerate(todo, 1):
    w, h = Image.open(m.ROT / r).size
    refs = m.SQ_REFS if w == h else m.WIDE_REFS
    lines.append(f"{i}. CONTENT reference: {m.ROT / r}\n   STYLE references: " + ", ".join(str(m.STRAIGHT_CLEAN / x) for x in refs)
                 + f"\n   Aspect: {'1:1 square' if w == h else '16:9 wide'}\n   Save as PNG: {m.RAW / r}")
style = m.STYLE.format(fill="80% (85% for wide)", canvas="square or wide 16:9 (as listed)")
print(f"""Generate {len(todo)} icons with your image generator, one image per item, and save each as a PNG at exactly the path given (create folders as needed). Never write any other file, never overwrite an existing file, never touch the wood-3d, wood-3d-straight or *-clean folders.

STYLE for every image:
{style}

TASK for every image: {m.CONVERT} Pass the CONTENT reference image and the STYLE reference images to the image generator as reference images.

ITEMS:
""" + "\n".join(lines) + "\n\nReply with the list of saved paths, and say which (if any) failed.")
