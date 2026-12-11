"""Measurement-picture fixes: app original is the exact reference. Prints an agy prompt for a batch."""
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iconkit  # noqa: E402
APP = iconkit.APP_ICONS
FIX = iconkit.ICONS / "_3d-flat-forward/fix"
STY = iconkit.ICONS / "wood-3d-straight-clean"
FAILS3 = {
 "diagrams/depth_chamfer.png": "the arrow measured the wrong distance twice. Draw EXACTLY TWO short horizontal dashed lines at the right of the bit: the UPPER one level with the TOP surface of the tall left block, the LOWER one level with the WIDE TOP EDGE of the V-shaped cone (where the cone meets the shank). Put ONE short double arrow BETWEEN those two lines. No third dashed line, nothing at the cone tip",
 "diagrams/vcarve_inlay_fit.png": "a stray grey triangle appeared at the upper right of the V; the ONLY grey is the small gap at the very bottom of the V, as in the reference. Keep the two gap measurements: G2 at the left and the lower one at the right",
}
FAILS2 = {
 "diagrams/copy_circles.png": "purple shadow under the curve and a smudge were added; NO shadow at all, and keep the L arrow below the curve",
 "diagrams/depth_chamfer.png": "the depth arrow sat BELOW the dashed lines; the short arrow must sit BETWEEN the two short dashed lines at the upper right, exactly as in the reference, with no third dashed line",
 "diagrams/keyhole_shape.png": "extra arrows were added on the left; only the three measurements of the reference: the large circle diameter, the slot width at the right end, and the length L below",
 "diagrams/nest_gaps.png": "the small orange circle (Dia) next to the square was missing and the sheet became wood; keep the light grey sheet, the square, the big circle, the small orange circle and the two gap arrows",
 "diagrams/vcarve_inlay_fit.png": "a grey tool was added inside the V and the lower gap measurement became an arrow; NO tool; the lower measurement is two dashed lines with a small double arrow between them at the right, like the G2 one at the left",
 "job_setup/plunge_z2.png": "extra arrows and dashed lines were added; ONLY the material block, the blue bit resting on it, and the small orange plunge marker at the right, exactly as in the reference",
}
FAILS = {
 "diagrams/arc_radius.png": "stray blank label box added; keep only the arc, centre dot and the radius arrow",
 "diagrams/circular_angle.png": "added a big wooden disc behind the squares; keep only the 6 squares, centre dot, dashed lines and angle arc",
 "diagrams/close_gap.png": "stray label box, smudge and purple shadow added",
 "diagrams/copy_circles.png": "stray orange box and dash-dot line added",
 "diagrams/depth_chamfer.png": "block shape changed and the depth arrow spans the wrong distance; copy the original block outline and the short D arrow between its two dashed lines exactly",
 "diagrams/depth_engrave.png": "depth arrow spans the whole block; it must be the SHORT arrow between the two dashed lines near the top, exactly as in the original",
 "diagrams/depth_profile.png": "extra blue blocks added inside the slot; the slot is simple, as in the original",
 "diagrams/depth_texture.png": "extra orange tab, stray bar and a green line added",
 "diagrams/drag_knife_pressure.png": "stray blue and tan label boxes added",
 "diagrams/fillet_radius.png": "stray blue label box added and centre point changed",
 "diagrams/keyhole_shape.png": "stray letter marks (L, I) and a leader line without meaning",
 "diagrams/nest_gaps.png": "stray label boxes and an extra dashed grid added",
 "diagrams/plate_layout.png": "many stray tan label boxes added; parts changed colour",
 "diagrams/text_height.png": "the word SALT became garbled shapes; letters must read S A L T clearly",
 "diagrams/thread_shape.png": "extra second diameter arrow and stray label boxes added",
 "diagrams/vcarve_inlay_fit.png": "a checkmark and white dashes replaced the G gap measurement",
 "drawing_forms/star_inner_radius.png": "two inward arrows; must be ONE short arrow from the centre dot to an INNER corner of the star",
 "drawing_forms/star_outer_radius.png": "arrow points inward from outside; must be ONE arrow from the centre dot to the TOP outer point",
 "job_setup/clearance_z1.png": "wrong subject (padlock); must be the bit above the material block with the clearance marker, as in the original",
 "job_setup/plunge_z2.png": "wrong subject (corner and pen); must be the bit resting on the material block with the plunge marker, as in the original",
}
def prompt(rels):
    items = []
    for i, r in enumerate(rels, 1):
        w, h = Image.open(APP / r).size
        sty = STY / ("diagrams/depth_inlay.png" if w != h else "modeling/generate_border.png")
        items.append(f"{i}. EXACT reference (the app's flat original): {APP / r}\n   Style reference: {sty}\n"
                     f"   Aspect: {'16:9 wide' if w != h else '1:1 square'}\n   What was wrong last time: {FAILS[r]}\n   Save as PNG: {FIX / r}")
    return f"""Redraw {len(rels)} Cut Craft icons with your image generator, one image per item, and save each as a PNG at exactly the given path (create folders). Never write any other file.

For EVERY item: copy the EXACT reference picture element for element: the same shapes in the same places, every measuring arrow and every dashed guide line exactly where the reference has it, measuring exactly the same distance, pointing the same way. Add NOTHING: no extra parts, no label boxes, no placeholder rectangles, no checkmarks, no extra arrows or lines, no shadows. Leave out the single measurement letters (R, W, D, H, A, G, L, P, Dia...) because the icon has no text, but keep everything else. Only change the rendering: soft rounded 3D forms with a satin finish, straight-on front view (no tilt, no rotation), warm light from the top left, a crisp slightly darker edge on every shape, same colours as the reference (blue lines and tools, tan material, orange arrows and dashes, grey points). Flat pure magenta #FF00FF background edge to edge, no shadow on it, never any magenta, pink or purple in the drawing. Pass the EXACT reference and the style reference to the image generator as reference images (the style reference is ONLY for the 3D finish; do not copy its subject).

ITEMS:
""" + "\n".join(items) + "\n\nReply with the saved paths and say which failed."
if __name__ == "__main__":
    rels = list(FAILS)[int(sys.argv[1]):int(sys.argv[2])]
    print(prompt(rels))
