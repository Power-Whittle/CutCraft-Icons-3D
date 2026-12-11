#!/usr/bin/env python3
"""
Batch generator for the missing Cut Craft "Wood 3D" icons described in
~/Downloads/missing-icons.md:
  - Group A: 12 new square (1024x1024) button icons
  - Group B: 32 wide 2:1 (1024x512) tip pictures (NO text/letters/numbers)
  - Group C: 40 wide 2:1 (1024x512) measurement diagrams (NO text/letters/numbers)
  - Group D: skipped (brand logos and 3D model renders)

Saves transparent RGBA PNGs into CC-Icons/wood-3d/...
and generates Light/Dark QA contact sheets in CC-Icons/_sheets/.
"""

import argparse
import base64
import concurrent.futures
import io
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iconkit  # noqa: E402

DEFAULT_MISSING_MD = iconkit.DOWNLOADS / "missing-icons.md"
DEFAULT_OUT = iconkit.ICONS
DEFAULT_CURRENT = iconkit.APP_ICONS
DEFAULT_MODEL = "gemini-3.1-flash-image"

SQUARE_STYLE_PROMPT = """\
Cut Craft "Wood 3D" icon style. A single, clear object on a flat pure magenta (#FF00FF) \
background edge to edge (no gradient, no shadow on the magenta, no checkerboard), centred, \
filling about 80% of a square canvas with an even empty margin on all sides. Soft, rounded \
3D forms, like small objects carved from smooth light maple and finished with satin varnish; \
colour parts look like painted wood or coloured enamel inlaid in the wood. One warm key light \
from the TOP LEFT: highlights on top-left edges, gentle shading toward the bottom right. \
No floor shadow onto the magenta background. Every shape has a crisp darker edge (a slightly \
darker shade of its own colour, about 1/16 of the canvas wide), so the icon reads on both \
light grey and near-black toolbars. Front or three-quarter view, gentle perspective, no \
extreme angles. Bold, simple silhouette; few parts; thick strokes (at least 1/12 of canvas); \
no fine lines, no tiny text, no noise, no photo realism, no busy wood grain (a faint, large \
grain at most). Colours only from the Cut Craft palette: wood (#F2D3A2 light, #D9A86C mid, \
#A8743D dark), accent blue #2F6FD6 for drawn lines, shapes and selection, toolpath green \
#23985A for cutting paths, action orange #F28C1E for arrows and active marks, red #D64541 \
only for delete/stop/laser, grey #8E99A6 for switched-off states, white #FFFFFF for paper \
and symbols on discs. Same look, same light and same scale as the attached style reference icons."""

WIDE_STYLE_PROMPT = """\
Cut Craft "Wood 3D" illustration style on a WIDE 2:1 horizontal canvas. A clean, clear \
diagram or scene on a flat pure magenta (#FF00FF) background edge to edge (no gradient, no \
shadow on the magenta, no checkerboard, no outer frame), centred, filling about 85% of the \
wide 2:1 canvas with an even empty margin on all sides. Soft, rounded 3D forms, like small \
objects carved from smooth light maple and finished with satin varnish; colour parts look \
like painted wood or coloured enamel inlaid in the wood. One warm key light from the TOP \
LEFT: highlights on top-left edges, gentle shading toward the bottom right. No floor shadow \
onto the magenta background. Every shape has a crisp darker edge (a slightly darker shade \
of its own colour), so it reads clearly on both light grey and dark charcoal panels. Clean, \
simple silhouettes; bold readable shapes; no photo realism, no busy wood grain (a faint, \
large grain at most). Colours only from the Cut Craft palette: wood (#F2D3A2 light, #D9A86C \
mid, #A8743D dark), accent blue #2F6FD6 for drawn lines, shapes and UI windows, toolpath \
green #23985A for cutting paths and ticks, action orange #F28C1E for measuring arrows, \
highlights and active marks, red #D64541 only for warnings/errors/common lines, grey #8E99A6 \
for neutral/inactive elements, white #FFFFFF for paper/cards/blanks. Same look and lighting \
as the attached Wood 3D style reference icons."""

SQUARE_STRAIGHT_STYLE_PROMPT = """\
Cut Craft "Wood 3D" icon style, STRICTLY STRAIGHT-ON FRONT VIEW (dead-on orthographic front \
elevation, 0-degree rotation, completely square to the camera — NO three-quarter angle, NO \
isometric tilt, NO rotated perspective). A single, clear object on a flat pure magenta (#FF00FF) \
background edge to edge (no gradient, no shadow on the magenta, no checkerboard), centred, \
filling about 80% of a square canvas with an even empty margin on all sides. Soft, rounded \
3D forms with gentle pillowed bevels, like small objects carved from smooth light maple and \
finished with satin varnish; colour parts look like painted wood or coloured enamel inlaid in \
the wood. One warm key light from the TOP LEFT: highlights on top-left bevels, gentle shading \
toward the bottom right. No floor shadow onto the magenta background. Every shape has a crisp \
darker edge (a slightly darker shade of its own colour, about 1/16 of the canvas wide), so the \
icon reads on both light grey and near-black toolbars. Bold, simple silhouette; few parts; thick \
strokes (at least 1/12 of canvas); no fine lines, no tiny text, no noise, no photo realism, no \
busy wood grain (a faint, large grain at most). Colours only from the Cut Craft palette: wood \
(#F2D3A2 light, #D9A86C mid, #A8743D dark), accent blue #2F6FD6 for drawn lines, shapes and \
selection, toolpath green #23985A for cutting paths, action orange #F28C1E for arrows and active \
marks, red #D64541 only for delete/stop/laser, grey #8E99A6 for switched-off states, white \
#FFFFFF for paper and symbols on discs."""

WIDE_STRAIGHT_STYLE_PROMPT = """\
Cut Craft "Wood 3D" illustration style on a WIDE 2:1 horizontal canvas, STRICTLY STRAIGHT-ON \
FRONT VIEW (dead-on orthographic front elevation, 0-degree rotation, completely square to the \
camera — NO three-quarter angle, NO isometric tilt, NO rotated perspective). A clean, clear \
diagram or scene on a flat pure magenta (#FF00FF) background edge to edge (no gradient, no \
shadow on the magenta, no checkerboard, no outer frame), centred, filling about 85% of the \
wide 2:1 canvas with an even empty margin on all sides. Soft, rounded 3D forms with gentle \
pillowed bevels, like small objects carved from smooth light maple and finished with satin \
varnish; colour parts look like painted wood or coloured enamel inlaid in the wood. One warm \
key light from the TOP LEFT: highlights on top-left bevels, gentle shading toward the bottom \
right. No floor shadow onto the magenta background. Every shape has a crisp darker edge (a \
slightly darker shade of its own colour), so it reads clearly on both light grey and dark \
charcoal panels. Clean, simple silhouettes; bold readable shapes; no photo realism, no busy \
wood grain (a faint, large grain at most). Colours only from the Cut Craft palette: wood \
(#F2D3A2 light, #D9A86C mid, #A8743D dark), accent blue #2F6FD6 for drawn lines, shapes and \
UI windows, toolpath green #23985A for cutting paths and ticks, action orange #F28C1E for \
measuring arrows, highlights and active marks, red #D64541 only for warnings/errors/common \
lines, grey #8E99A6 for neutral/inactive elements, white #FFFFFF for paper/cards/blanks."""

DEFAULT_STYLE_REFS = [
    "wood-3d/drawing/create_vectors/draw_circle.png",
    "wood-3d/toolpaths/pocket_toolpath.png",
    "wood-3d/modeling/create_shape_round.png",
    "wood-3d/file/save.png",
]

ALL_STYLE_REFS = [
    "wood-3d/drawing/create_vectors/draw_circle.png",
    "wood-3d/toolpaths/pocket_toolpath.png",
    "wood-3d/toolpaths/cut_climb_inside.png",
    "wood-3d/toolpaths/cut_conventional_inside.png",
    "wood-3d/modeling/create_shape_round.png",
    "wood-3d/file/save.png",
    "wood-3d/snapping/grid_snapping_on.png",
    "wood-3d/snapping/grid_snapping_off.png",
    "wood-3d/toolpaths/delete_toolpath.png",
]

SHARED_ROTARY_ICONS = {
    "wood-3d/toolpaths/rotary_roughing_toolpath.png",
    "wood-3d/toolpaths/rotary_finishing_toolpath.png",
    "wood-3d/toolpaths/rotary_locked_angles_toolpath.png",
    "wood-3d/toolpaths/rotary_details_toolpath.png",
}


def parse_missing_md(md_path: Path) -> list[dict]:
    items = []
    group = None
    with md_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("## A."):
                group = "A"
                continue
            elif line.startswith("## B."):
                group = "B"
                continue
            elif line.startswith("## C."):
                group = "C"
                continue
            elif line.startswith("## D."):
                group = "D"
                continue

            if group not in ("A", "B", "C"):
                continue
            if not line.startswith("| `wood-3d/"):
                continue

            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            save_as = cols[0].strip("`").strip()
            folder = "/".join(save_as.split("/")[1:-1])

            if group == "A" and len(cols) >= 4:
                items.append(
                    {
                        "group": "A",
                        "save_as": save_as,
                        "rel_current": save_as.removeprefix("wood-3d/"),
                        "folder": folder,
                        "context": cols[1],
                        "looks_like_now": cols[2],
                        "draw_this": cols[3],
                        "size": (1024, 1024),
                        "aspect_ratio": "1:1",
                    }
                )
            elif group == "B" and len(cols) >= 3:
                items.append(
                    {
                        "group": "B",
                        "save_as": save_as,
                        "rel_current": save_as.removeprefix("wood-3d/"),
                        "folder": folder,
                        "context": cols[1],
                        "looks_like_now": cols[2],
                        "draw_this": cols[2],
                        "size": (1024, 512),
                        "aspect_ratio": "16:9",  # resized cleanly to 2:1 without stretching
                    }
                )
            elif group == "C" and len(cols) >= 3:
                items.append(
                    {
                        "group": "C",
                        "save_as": save_as,
                        "rel_current": save_as.removeprefix("wood-3d/"),
                        "folder": folder,
                        "context": cols[1],
                        "looks_like_now": cols[2],
                        "draw_this": cols[2],
                        "size": (1024, 512),
                        "aspect_ratio": "16:9",
                    }
                )
    return items


def encode_image_on_bg(
    path: Path, bg_rgba: tuple[int, int, int, int], max_dim: int = 384
) -> dict | None:
    if not path.is_file():
        return None
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    scale = min(1.0, max_dim / max(w, h))
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    if (nw, nh) != (w, h):
        im = im.resize((nw, nh), Image.LANCZOS)
    bg = Image.new("RGBA", im.size, bg_rgba)
    bg.alpha_composite(im)
    buf = io.BytesIO()
    bg.convert("RGB").save(buf, format="JPEG", quality=90)
    return {
        "inline_data": {
            "mime_type": "image/jpeg",
            "data": base64.b64encode(buf.getvalue()).decode("ascii"),
        }
    }


def load_ref_parts(out_root: Path, ref_paths: list[str]) -> list[dict]:
    parts = []
    for rel in ref_paths:
        part = encode_image_on_bg(out_root / rel, (255, 0, 255, 255), max_dim=256)
        if part:
            parts.append(part)
    return parts


def key_out_magenta(
    raw_bytes: bytes,
    dst_path: Path,
    target_size: tuple[int, int] = (1024, 1024),
    raw_dst: Path | None = None,
) -> None:
    if raw_dst is not None:
        iconkit.write_atomic(raw_dst, raw_bytes)

    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    corners = np.concatenate(
        [
            arr[:8, :8, :3].reshape(-1, 3),
            arr[:8, -8:, :3].reshape(-1, 3),
            arr[-8:, :8, :3].reshape(-1, 3),
            arr[-8:, -8:, :3].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_rgb = np.median(corners, axis=0)

    d_corner = np.linalg.norm(arr[:, :, :3] - bg_rgb[None, None, :], axis=2)
    d_pure = np.sqrt((255.0 - r) ** 2 + g ** 2 + (255.0 - b) ** 2)
    dist = np.minimum(d_corner, d_pure)

    alpha = np.clip((dist - 55.0) / 50.0, 0.0, 1.0) * 255.0
    arr[:, :, 3] = alpha

    fringe = (alpha > 0) & (alpha < 255)
    arr[fringe, 0] = np.minimum(arr[fringe, 0], arr[fringe, 1] + 20.0)
    arr[fringe, 2] = np.minimum(arr[fringe, 2], arr[fringe, 1] + 20.0)

    keyed = Image.fromarray(arr.astype(np.uint8), "RGBA")

    tw, th = target_size
    # Always cropped to what is drawn and fitted with an even margin, whatever size the model
    # returned, so every icon sits at the same scale (16:9 becomes a crisp 2:1 1024x512 too).
    bbox = keyed.getbbox()
    if bbox:
        cropped = keyed.crop(bbox)
        margin_ratio = 0.08 if tw == th else 0.06
        max_w = int(round(tw * (1.0 - 2 * margin_ratio)))
        max_h = int(round(th * (1.0 - 2 * margin_ratio)))
        cw, ch = cropped.size
        scale = min(max_w / cw, max_h / ch)
        nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
        resized = cropped.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        canvas.alpha_composite(resized, ((tw - nw) // 2, (th - nh) // 2))
        keyed = canvas
    elif keyed.size != (tw, th):
        keyed = keyed.resize((tw, th), Image.LANCZOS)

    iconkit.save_atomic(keyed, dst_path)


class VertexTokenProvider:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._token: str | None = None
        self._fetched_at: float = 0.0

    def get(self, force_refresh: bool = False) -> str:
        with self._lock:
            now = time.time()
            if force_refresh or not self._token or (now - self._fetched_at) > 2400:
                out = subprocess.check_output(
                    ["gcloud", "auth", "print-access-token"],
                    text=True,
                ).strip()
                if not out:
                    raise RuntimeError("gcloud auth print-access-token returned empty token")
                self._token = out
                self._fetched_at = now
            return self._token


def is_valid_icon(path: Path, expected_size: tuple[int, int] | None = None) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        with Image.open(path) as im:
            im.verify()
        if expected_size is not None:
            with Image.open(path) as im:
                if im.size != expected_size:
                    return False
        return True
    except Exception:
        return False


def build_prompt_and_parts(
    item: dict,
    ref_parts: list[dict],
    out_root: Path,
    current_root: Path,
    view: str = "default",
) -> list[dict]:
    parts: list[dict] = []
    if ref_parts:
        if view == "straight":
            parts.append(
                {
                    "text": (
                        "Material & colour references from the Cut Craft Wood 3D icon set "
                        "(use ONLY for satin-varnished maple/enamel texture, lighting, dark rim edge, "
                        "and palette — DO NOT copy their tilted/three-quarter camera angle; "
                        "render the new icon strictly STRAIGHT-ON front-facing):"
                    )
                }
            )
        else:
            parts.append({"text": "Style reference icons from this exact Cut Craft Wood 3D icon set:"})
        parts.extend(ref_parts)

    # Extra Wood 3D peers for consistency
    if item["rel_current"] == "view/split_picture_in_picture.png":
        peer_parts = []
        for rel in ("wood-3d/view/split_side_by_side.png", "wood-3d/view/split_over_and_under.png"):
            p = encode_image_on_bg(out_root / rel, (255, 0, 255, 255), max_dim=256)
            if p:
                peer_parts.append(p)
        if peer_parts:
            parts.append(
                {"text": "Match the exact window frame style of these two existing Wood 3D split-view icons:"}
            )
            parts.extend(peer_parts)
    elif item["save_as"] in SHARED_ROTARY_ICONS or ("wood-3d/" + item["rel_current"]) in SHARED_ROTARY_ICONS:
        p = encode_image_on_bg(
            out_root / "wood-3d/toolpaths/rotary_machining_toolpath.png",
            (255, 0, 255, 255),
            max_dim=256,
        )
        if p:
            parts.append(
                {
                    "text": (
                        "Existing Wood 3D rotary_machining_toolpath icon for style consistency ONLY — "
                        "the new icon MUST look clearly different from this one as described below:"
                    )
                }
            )
            parts.append(p)
    elif item["rel_current"] in ("view/pace_walk.png", "view/pace_sprint.png"):
        p = encode_image_on_bg(out_root / "wood-3d/view/pace_run.png", (255, 0, 255, 255), max_dim=256)
        if p:
            parts.append(
                {
                    "text": (
                        "Match this exact all-natural light-maple jointed wooden artist mannequin "
                        "(natural wood head and wooden body — NO white body, NO blue head), "
                        "just in the new pose described below:"
                    )
                }
            )
            parts.append(p)

    # Attach current original icon as visual layout reference (except shared rotary & old white stick-figure pace icons)
    skip_current = (
        ("wood-3d/" + item["rel_current"]) in SHARED_ROTARY_ICONS
        or item["rel_current"].startswith("view/pace_")
    )
    if not skip_current:
        curr_path = current_root / item["rel_current"]
        curr_part = encode_image_on_bg(curr_path, (245, 246, 248, 255), max_dim=448)
        if curr_part:
            parts.append(
                {
                    "text": (
                        "Current picture in the app today (use this for the scene/composition/layout, "
                        "converting it into the Wood 3D style"
                        + (
                            " in a STRICTLY STRAIGHT-ON front view"
                            if view == "straight"
                            else ""
                        )
                        + (
                            " and REMOVING ALL text, letters, and numbers completely):"
                            if item["group"] in ("B", "C")
                            else "):"
                        )
                    )
                }
            )
            parts.append(curr_part)

    sq_prompt = SQUARE_STRAIGHT_STYLE_PROMPT if view == "straight" else SQUARE_STYLE_PROMPT
    wd_prompt = WIDE_STRAIGHT_STYLE_PROMPT if view == "straight" else WIDE_STYLE_PROMPT
    straight_reminder = (
        " CAMERA ANGLE: Strictly straight-on orthographic front view (0-degree rotation, flat to the camera — NO three-quarter perspective or tilt)."
        if view == "straight"
        else ""
    )

    if item["group"] == "A":
        extra_pace = (
            " Entire figure including head and limbs must be natural satin-varnished light-maple wood (no white fill, no blue helmet/head)."
            if item["rel_current"].startswith("view/pace_")
            else ""
        )
        prompt_lines = [
            sq_prompt,
            f"What this button does: {item['context']}",
            f"Draw this icon: {item['draw_this']}{extra_pace}{straight_reminder}",
            "Match the exact lighting, rounded satin-varnished maple/enamel 3D look, dark rim edge, "
            "and flat #FF00FF magenta background. Return ONLY the image.",
        ]
    elif item["group"] == "B":
        prompt_lines = [
            wd_prompt,
            f"Tip context: {item['context']}",
            f"Scene to draw in Wood 3D style: {item['draw_this']}{straight_reminder}",
            "CRITICAL NO-TEXT RULE: Draw ZERO text, ZERO letters, ZERO numbers, ZERO punctuation anywhere in the image. "
            "Draw every keyboard key cap completely BLANK. Draw every number box, page, sign, or ruler label completely BLANK "
            "with clean empty space where letters or numbers will be overlaid later.",
            "Keep the same left-to-right composition and visual story as the attached current tip picture, "
            "rendered in the Wood 3D satin-varnished maple & enamel style on a flat pure #FF00FF magenta background. Return ONLY the image.",
        ]
    else:  # Group C
        prompt_lines = [
            wd_prompt,
            f"Where this diagram appears: {item['context']}",
            f"Diagram to draw in Wood 3D style: {item['draw_this']}{straight_reminder}",
            "CRITICAL NO-TEXT RULE: Draw ZERO letters, ZERO numbers, ZERO text labels anywhere in the image "
            "(do NOT draw D, D1, W, H, H2, R, A, A2, G, L, P, O, T, B, Dia, or any words — even on text_height, "
            "draw simple blank geometric letter-block bars or clean blue block shapes without readable letters, or keep clean blank space). "
            "Keep the exact cross-section, shape, orange measuring arrows, and dashed guide lines from the attached current diagram, "
            "leaving a clear empty space beside or at the end of each measuring arrow where its letter will be added later.",
            "Render in the Wood 3D satin-varnished maple & enamel style on a flat pure #FF00FF magenta background. Return ONLY the image.",
        ]

    parts.append({"text": "\n".join(prompt_lines)})
    return parts


def call_gemini_image(
    api_key: str | None,
    model: str,
    item: dict,
    parts: list[dict],
    vertex_project: str | None = None,
    vertex_location: str = "global",
    token_provider: VertexTokenProvider | None = None,
    max_retries: int = 8,
) -> bytes:
    # the API key in a header, never in the URL, where proxies and logs keep it
    url, base_headers = iconkit.endpoint(model, api_key, vertex_project, vertex_location)

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {
                "aspectRatio": item["aspect_ratio"],
            },
        },
    }
    data = json.dumps(payload).encode("utf-8")

    backoff = 6.0
    for attempt in range(1, max_retries + 1):
        headers = dict(base_headers)
        if vertex_project:
            assert token_provider is not None
            headers["Authorization"] = f"Bearer {token_provider.get(force_refresh=(attempt > 1))}"
            headers["X-Goog-User-Project"] = vertex_project

        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code in (401, 429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 60.0)
                continue
            raise RuntimeError(f"HTTP {e.code} for {item['save_as']}: {err_body[:400]}") from e
        except Exception:
            if attempt < max_retries:
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 60.0)
                continue
            raise

        for cand in body.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return base64.b64decode(inline["data"])

        if attempt < max_retries:
            time.sleep(backoff)
            backoff = min(backoff * 2.0, 60.0)
            continue
        raise RuntimeError(f"No image returned for {item['save_as']}: {str(body)[:400]}")

    raise RuntimeError(f"Exhausted retries for {item['save_as']}")


def build_group_sheet(out_root: Path, sheet_name: str, items: list[dict], wide: bool) -> Path | None:
    present = [it for it in items if (out_root / it["save_as"]).exists()]
    if not present:
        return None

    sheets_dir = out_root / "_sheets"
    sheets_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = sheets_dir / f"{sheet_name}.png"

    if not wide:
        row_h = 84
        w, h = 720, len(present) * row_h + 46
        can = Image.new("RGBA", (w, h), (242, 243, 246, 255))
        d = ImageDraw.Draw(can)
        d.rectangle([w // 2, 0, w, h], fill=(28, 29, 34, 255))
        for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
            ox = half * (w // 2)
            d.text((ox + 12, 10), f"{sheet_name} ({'LIGHT' if half == 0 else 'DARK'} 64/32/24px)", fill=fg)
        for idx, it in enumerate(present):
            im = Image.open(out_root / it["save_as"]).convert("RGBA")
            label = Path(it["save_as"]).stem[:24]
            y0 = 38 + idx * row_h
            for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
                ox = half * (w // 2)
                d.text((ox + 12, y0 + 24), label, fill=fg)
                can.alpha_composite(im.resize((64, 64), Image.LANCZOS), (ox + 185, y0 + 4))
                can.alpha_composite(im.resize((32, 32), Image.LANCZOS), (ox + 262, y0 + 20))
                can.alpha_composite(im.resize((24, 24), Image.LANCZOS), (ox + 306, y0 + 24))
    else:
        pw, ph = 224, 112
        row_h = ph + 28
        w, h = 880, len(present) * row_h + 46
        can = Image.new("RGBA", (w, h), (242, 243, 246, 255))
        d = ImageDraw.Draw(can)
        d.rectangle([w // 2, 0, w, h], fill=(28, 29, 34, 255))
        for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
            ox = half * (w // 2)
            d.text((ox + 12, 10), f"{sheet_name} ({'LIGHT' if half == 0 else 'DARK'} 224x112)", fill=fg)
        for idx, it in enumerate(present):
            im = Image.open(out_root / it["save_as"]).convert("RGBA")
            label = Path(it["save_as"]).stem[:24]
            y0 = 38 + idx * row_h
            for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
                ox = half * (w // 2)
                d.text((ox + 12, y0 + 48), label, fill=fg)
                can.alpha_composite(im.resize((pw, ph), Image.LANCZOS), (ox + 196, y0 + 8))

    can.save(sheet_path)
    return sheet_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate missing Cut Craft Wood 3D icons from missing-icons.md.")
    parser.add_argument("--md", type=Path, default=DEFAULT_MISSING_MD)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--current-dir", type=Path, default=DEFAULT_CURRENT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--vertex-project", help="Use Vertex AI on this GCP project via gcloud auth")
    parser.add_argument("--vertex-location", default="global", help="Vertex AI location (default: global)")
    parser.add_argument("--group", choices=["A", "B", "C", "all"], default="all")
    parser.add_argument("--subdir", default="wood-3d", help="Output root subfolder inside --out (default: wood-3d)")
    parser.add_argument("--view", choices=["default", "straight"], default="default", help="Camera view angle")
    parser.add_argument("--only", help="Only process icons whose path contains this substring")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--delay", type=float, default=0.3)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--all-refs", action="store_true")
    parser.add_argument("--keep-raw", action="store_true")
    parser.add_argument("--sheets", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    all_items = parse_missing_md(args.md)
    if args.subdir != "wood-3d":
        for it in all_items:
            it["save_as"] = f"{args.subdir}/{it['rel_current']}"
    items = all_items
    if args.group != "all":
        items = [it for it in items if it["group"] == args.group]
    if args.only:
        items = [it for it in items if args.only in it["save_as"]]

    already = [it for it in items if is_valid_icon(args.out / it["save_as"], it["size"]) and not args.force]
    todo = [it for it in items if not is_valid_icon(args.out / it["save_as"], it["size"]) or args.force]
    if args.limit > 0:
        todo = todo[: args.limit]

    print(
        f"Matched: {len(items)} (A={sum(i['group']=='A' for i in items)}, "
        f"B={sum(i['group']=='B' for i in items)}, C={sum(i['group']=='C' for i in items)}) | "
        f"Already valid: {len(already)} | To generate: {len(todo)}"
    )
    if args.dry_run:
        for it in todo[:30]:
            curr_ok = (args.current_dir / it["rel_current"]).is_file()
            print(f"  [{it['group']}] {it['save_as']} ({it['size'][0]}x{it['size'][1]}, curr={curr_ok})")
        if len(todo) > 30:
            print(f"  ... and {len(todo) - 30} more")
        return 0

    api_key = None
    token_provider = None
    if args.vertex_project:
        token_provider = VertexTokenProvider()
        token_provider.get()
    else:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            for env_file in (args.out / ".env", Path.home() / ".env"):
                if env_file.is_file():
                    for line in env_file.read_text(encoding="utf-8").splitlines():
                        line = line.strip()
                        if line.startswith(("GEMINI_API_KEY=", "GOOGLE_API_KEY=")):
                            api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
                if api_key:
                    break
        if not api_key:
            print("Error: pass --vertex-project <PROJECT_ID> or set GEMINI_API_KEY (or put it in CC-Icons/.env).", file=sys.stderr)
            return 1

    refs = ALL_STYLE_REFS if args.all_refs else DEFAULT_STYLE_REFS
    ref_parts = load_ref_parts(args.out, refs)
    backend = f"Vertex AI ({args.vertex_project}/{args.vertex_location})" if args.vertex_project else "Gemini API"
    print(f"Loaded {len(ref_parts)} style ref(s). Backend: {backend} | Model: {args.model}")

    failed = []
    done_count = 0

    def process_one(it: dict) -> tuple[dict, str | None]:
        dst = args.out / it["save_as"]
        if not args.force and is_valid_icon(dst, it["size"]):
            return it, "SKIPPED"
        raw_dst = (args.out / "_raw" / it["save_as"]).with_suffix(".jpg") if args.keep_raw else None
        try:
            parts = build_prompt_and_parts(it, ref_parts, args.out, args.current_dir, view=args.view)
            raw = call_gemini_image(
                api_key=api_key,
                model=args.model,
                item=it,
                parts=parts,
                vertex_project=args.vertex_project,
                vertex_location=args.vertex_location,
                token_provider=token_provider,
            )
            key_out_magenta(raw, dst, target_size=it["size"], raw_dst=raw_dst)
            if args.delay > 0:
                time.sleep(args.delay)
            return it, None
        except Exception as e:
            return it, str(e)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(process_one, it) for it in todo]
        for fut in concurrent.futures.as_completed(futures):
            it, err = fut.result()
            if err == "SKIPPED":
                print(f"[SKIP] {it['save_as']}", flush=True)
            elif err:
                failed.append((it["save_as"], err))
                print(f"[FAIL] {it['save_as']}: {err}", file=sys.stderr, flush=True)
            else:
                done_count += 1
                print(f"[{done_count}/{len(todo)}] OK [{it['group']}] {it['save_as']}", flush=True)

    if args.sheets:
        prefix = "" if args.subdir == "wood-3d" else f"{args.subdir}__"
        groups_present = {it["group"] for it in items}
        if "A" in groups_present:
            sp = build_group_sheet(args.out, f"{prefix}missing_group_a", [i for i in all_items if i["group"] == "A"], wide=False)
            if sp:
                print(f"[SHEET] {sp}", flush=True)
        if "B" in groups_present:
            sp = build_group_sheet(args.out, f"{prefix}tips", [i for i in all_items if i["group"] == "B"], wide=True)
            if sp:
                print(f"[SHEET] {sp}", flush=True)
        if "C" in groups_present:
            sp = build_group_sheet(args.out, f"{prefix}diagrams", [i for i in all_items if i["group"] == "C"], wide=True)
            if sp:
                print(f"[SHEET] {sp}", flush=True)

    print(f"\nFinished: {done_count} generated, {len(failed)} failed.", flush=True)
    if failed:
        for name, err in failed:
            print(f"  FAILED: {name}: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
