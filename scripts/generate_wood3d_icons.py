#!/usr/bin/env python3
"""
Batch generator for the Cut Craft "Wood 3D" icon set using the Gemini API
(gemini-3.1-flash-image) with your GEMINI_API_KEY (GDP / Google Cloud / AI Studio).

Reads ~/Downloads/cut-craft-wood-3d-icon-brief.md, skips Phase 3 and
brand logos, attaches the approved style-test icons as visual references, keys out
#FF00FF magenta to transparent 1024x1024 RGBA PNGs, and saves directly into
CC-Icons/wood-3d/...

Usage:
  export GEMINI_API_KEY="your-key-here"
  python3 generate_wood3d_icons.py --dry-run
  python3 generate_wood3d_icons.py --folder common
  python3 generate_wood3d_icons.py                 # generate all remaining Phase 1+2 icons
"""

import argparse
import base64
import concurrent.futures
import io
import json
import os
import re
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

DEFAULT_BRIEF = iconkit.DOWNLOADS / "cut-craft-wood-3d-icon-brief.md"
DEFAULT_OUT = iconkit.ICONS
DEFAULT_MODEL = "gemini-3.1-flash-image"

MASTER_STYLE_PROMPT = """\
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

# Icons that Section 5 explicitly says must be drawn identically
# Icons drawn once and used in two places: each group is generated once and copied to the rest.
TWIN_GROUPS = [
    ("wood-3d/common/save.png", "wood-3d/file/save.png"),
    ("wood-3d/common/open.png", "wood-3d/file/open.png"),
    ("wood-3d/toolpaths/tool_database.png", "wood-3d/common/tool_database.png"),
]


def plan_twins(todo: list[dict], valid) -> tuple[list[dict], list[tuple[str, str]]]:
    """What to generate and what to copy (to, from) so twins come out identical: a twin wanted
    while one of its group is there (`valid(path)`) is copied from it; of a group with none
    there, the first wanted is generated and copied to the others wanted."""
    group_of = {p: g for g in TWIN_GROUPS for p in g}
    generate, copies, source = [], [], {}
    for it in todo:
        group = group_of.get(it["save_as"])
        if group is None:
            generate.append(it)
            continue
        if group not in source:
            have = next((p for p in group if p != it["save_as"] and valid(p)), None)
            source[group] = have or it["save_as"]
            if have is None:
                generate.append(it)
                continue
        copies.append((it["save_as"], source[group]))
    return generate, copies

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


def parse_brief(brief_path: Path, include_phase3: bool = False) -> list[dict]:
    items = []
    in_phase3 = False
    with brief_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("### Phase 3"):
                in_phase3 = True
            if in_phase3 and not include_phase3:
                continue
            m = re.match(
                r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$",
                line,
            )
            if not m:
                continue
            idx, save_as, where, draw_this, at24 = m.groups()
            if (
                save_as.startswith("~~")
                or "DO NOT DRAW" in draw_this
                or "KEEP ORIGINAL" in draw_this
            ):
                continue
            save_as = save_as.strip("`").strip()
            if not save_as.startswith("wood-3d/"):
                continue
            folder = "/".join(save_as.split("/")[1:-1])
            items.append(
                {
                    "num": int(idx),
                    "save_as": save_as,
                    "folder": folder,
                    "where": where,
                    "draw_this": draw_this,
                    "at24": at24,
                }
            )
    return items


def load_ref_parts(out_root: Path, ref_paths: list[str]) -> list[dict]:
    """Composite transparent style-reference PNGs onto #FF00FF at 256x256 JPEG for compact API payloads."""
    parts = []
    for rel in ref_paths:
        p = out_root / rel
        if not p.exists():
            continue
        im = Image.open(p).convert("RGBA").resize((256, 256), Image.LANCZOS)
        bg = Image.new("RGBA", (256, 256), (255, 0, 255, 255))
        bg.alpha_composite(im)
        buf = io.BytesIO()
        bg.convert("RGB").save(buf, format="JPEG", quality=88)
        parts.append(
            {
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": base64.b64encode(buf.getvalue()).decode("ascii"),
                }
            }
        )
    return parts


def key_out_magenta(raw_bytes: bytes, dst_path: Path, raw_dst: Path | None = None) -> None:
    if raw_dst is not None:
        iconkit.write_atomic(raw_dst, raw_bytes)

    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    if im.size != (1024, 1024):
        im = im.resize((1024, 1024), Image.LANCZOS)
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

    iconkit.save_atomic(Image.fromarray(arr.astype(np.uint8), "RGBA"), dst_path)


class VertexTokenProvider:
    """Fetches and caches a gcloud OAuth access token, refreshing every 40 minutes."""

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


def is_valid_icon(path: Path) -> bool:
    """Return True if path already exists and is a readable, non-empty RGBA PNG."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def call_gemini_image(
    api_key: str | None,
    model: str,
    item: dict,
    ref_parts: list[dict],
    vertex_project: str | None = None,
    vertex_location: str = "global",
    token_provider: VertexTokenProvider | None = None,
    max_retries: int = 8,
) -> bytes:
    # the API key in a header, never in the URL, where proxies and logs keep it
    url, base_headers = iconkit.endpoint(model, api_key, vertex_project, vertex_location)

    prompt_lines = [
        MASTER_STYLE_PROMPT,
        f"Icon: {item['draw_this']}",
    ]
    if item["at24"]:
        prompt_lines.append(f"Small-size rule (at 24 px): {item['at24']}")
    prompt_lines.append(
        "Match the exact lighting, rounded satin-varnished maple/enamel 3D look, dark rim edge, "
        "and flat #FF00FF magenta background of the attached style reference icons. Return ONLY the image."
    )
    prompt_text = "\n".join(prompt_lines)

    parts = []
    if ref_parts:
        parts.append({"text": "Style reference icons from this exact Cut Craft Wood 3D icon set:"})
        parts.extend(ref_parts)
    parts.append({"text": prompt_text})

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {
                "aspectRatio": "1:1",
            },
        },
    }
    data = json.dumps(payload).encode("utf-8")

    backoff = 8.0
    for attempt in range(1, max_retries + 1):
        headers = dict(base_headers)
        if vertex_project:
            assert token_provider is not None
            headers["Authorization"] = f"Bearer {token_provider.get(force_refresh=(attempt > 1))}"
            headers["X-Goog-User-Project"] = vertex_project

        req = urllib.request.Request(
            url,
            data=data,
            headers=headers,
            method="POST",
        )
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


def build_folder_sheet(out_root: Path, folder: str, items: list[dict]) -> Path | None:
    folder_items = [it for it in items if it["folder"] == folder and (out_root / it["save_as"]).exists()]
    if not folder_items:
        return None

    row_h = 84
    w, h = 680, len(folder_items) * row_h + 46
    can = Image.new("RGBA", (w, h), (242, 243, 246, 255))
    d = ImageDraw.Draw(can)
    d.rectangle([w // 2, 0, w, h], fill=(28, 29, 34, 255))
    for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
        ox = half * (w // 2)
        d.text((ox + 12, 10), f"{folder}  ({'LIGHT' if half == 0 else 'DARK'} 64/32/24px)", fill=fg)

    for idx, it in enumerate(folder_items):
        im = Image.open(out_root / it["save_as"]).convert("RGBA")
        label = Path(it["save_as"]).stem[:22]
        y0 = 38 + idx * row_h
        for half, fg in ((0, (35, 38, 45, 255)), (1, (225, 228, 234, 255))):
            ox = half * (w // 2)
            d.text((ox + 12, y0 + 24), label, fill=fg)
            can.alpha_composite(im.resize((64, 64), Image.LANCZOS), (ox + 165, y0 + 4))
            can.alpha_composite(im.resize((32, 32), Image.LANCZOS), (ox + 242, y0 + 20))
            can.alpha_composite(im.resize((24, 24), Image.LANCZOS), (ox + 286, y0 + 24))

    sheets_dir = out_root / "_sheets"
    sheets_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = sheets_dir / f"{folder.replace('/', '__')}.png"
    can.save(sheet_path)
    return sheet_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Cut Craft Wood 3D icons via Gemini API.")
    parser.add_argument("--brief", type=Path, default=DEFAULT_BRIEF)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--vertex-project", help="Use Vertex AI on this GCP project via gcloud auth")
    parser.add_argument("--vertex-location", default="global", help="Vertex AI location (default: global)")
    parser.add_argument("--folder", help="Only process a specific folder (e.g. common, file, toolpaths)")
    parser.add_argument("--only", help="Only process icons whose path contains this substring")
    parser.add_argument("--limit", type=int, default=0, help="Max number of icons to generate in this run")
    parser.add_argument("--workers", type=int, default=2, help="Parallel API workers (default: 2)")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds to sleep per worker between calls")
    parser.add_argument("--force", action="store_true", help="Overwrite existing valid icons")
    parser.add_argument("--all-refs", action="store_true", help="Attach all 9 style-test icons instead of 4")
    parser.add_argument("--no-refs", action="store_true", help="Do not attach style reference images")
    parser.add_argument("--keep-raw", action="store_true", help="Keep raw #FF00FF images in _raw/")
    parser.add_argument("--sheets", action="store_true", help="Generate Light/Dark QA contact sheets after run")
    parser.add_argument("--dry-run", action="store_true", help="Show pending icons without calling API")
    args = parser.parse_args()

    items = parse_brief(args.brief)
    if args.folder:
        items = [it for it in items if it["folder"] == args.folder]
    if args.only:
        items = [it for it in items if args.only in it["save_as"]]

    already = [it for it in items if is_valid_icon(args.out / it["save_as"]) and not args.force]
    todo = [it for it in items if not is_valid_icon(args.out / it["save_as"]) or args.force]
    if args.limit > 0:
        todo = todo[: args.limit]

    print(f"Total matched: {len(items)} | Already available (valid PNG): {len(already)} | To generate: {len(todo)}")
    if args.dry_run:
        for it in todo[:25]:
            print(f"  [{it['num']:3d}] {it['save_as']} -> {it['draw_this'][:80]}")
        if len(todo) > 25:
            print(f"  ... and {len(todo) - 25} more")
        return 0

    api_key = None
    token_provider = None
    if args.vertex_project:
        token_provider = VertexTokenProvider()
        token_provider.get()  # verify gcloud auth works upfront
    else:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            print(
                "Error: pass --vertex-project <PROJECT_ID> or set GEMINI_API_KEY in your environment.",
                file=sys.stderr,
            )
            return 1

    # twins: one of each group generated (or one already there), copied to the others after
    todo, twin_copies = plan_twins(
        todo, valid=lambda p: not args.force and is_valid_icon(args.out / p)
    )

    ref_parts = []
    if not args.no_refs:
        refs = ALL_STYLE_REFS if args.all_refs else DEFAULT_STYLE_REFS
        ref_parts = load_ref_parts(args.out, refs)
        backend = f"Vertex AI ({args.vertex_project}/{args.vertex_location})" if args.vertex_project else "Gemini API"
        print(f"Loaded {len(ref_parts)} style reference image(s). Backend: {backend} | Model: {args.model}")

    failed = []
    done_count = 0

    def process_one(it: dict) -> tuple[dict, str | None]:
        dst = args.out / it["save_as"]
        if not args.force and is_valid_icon(dst):
            return it, "SKIPPED"
        raw_dst = (args.out / "_raw" / it["save_as"]).with_suffix(".jpg") if args.keep_raw else None
        try:
            raw = call_gemini_image(
                api_key=api_key,
                model=args.model,
                item=it,
                ref_parts=ref_parts,
                vertex_project=args.vertex_project,
                vertex_location=args.vertex_location,
                token_provider=token_provider,
            )
            key_out_magenta(raw, dst, raw_dst=raw_dst)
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
                print(f"[SKIP] {it['save_as']} (already exists)")
            elif err:
                failed.append((it["save_as"], err))
                print(f"[FAIL] {it['save_as']}: {err}", file=sys.stderr)
            else:
                done_count += 1
                print(f"[{done_count}/{len(todo)}] OK {it['save_as']}")

    # each twin made the same as the one of its group drawn (or already there)
    for dst_rel, src_rel in twin_copies:
        src_p = args.out / src_rel
        if is_valid_icon(src_p):
            iconkit.write_atomic(args.out / dst_rel, src_p.read_bytes())
            print(f"[COPY] {dst_rel} <= {src_rel}")
        else:
            failed.append((dst_rel, f"its twin {src_rel} was not made"))

    if args.sheets:
        all_items = parse_brief(args.brief)
        folders = sorted({it["folder"] for it in items})
        for fl in folders:
            sp = build_folder_sheet(args.out, fl, all_items)
            if sp:
                print(f"[SHEET] {sp}")

    print(f"\nFinished: {done_count} generated, {len(failed)} failed.")
    if failed:
        print("Re-run the same command to retry only the failed icons.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
