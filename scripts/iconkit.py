"""What every icon script shares: where things are, writing an image so a stopped run never
leaves half of one, telling a finished image from a broken one, and the Gemini endpoint.

Folders follow this file, so the scripts run wherever CC-Icons is. The app's icons are in the
PowerWhittle repo: $PW_REPO when set, else Power-Whittle/main-build beside CC-Icons.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

ICONS = Path(__file__).resolve().parent
REPO = Path(os.environ.get("PW_REPO") or ICONS.parent / "Power-Whittle" / "main-build")
APP_ICONS = REPO / "assets" / "icons"
DOWNLOADS = Path.home() / "Downloads"
# the Google Cloud project the Vertex AI scripts bill to; kept out of the code
VERTEX_PROJECT = os.environ.get("VERTEX_PROJECT")


def write_atomic(dst: Path, data: bytes) -> None:
    """`data` at `dst`, all of it or none: written beside it, then moved into place."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dst.parent, prefix=f".{dst.name}.", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dst)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def save_atomic(image, dst: Path, fmt: str = "PNG") -> None:
    """A PIL image saved to `dst` the same way: whole or not at all."""
    import io

    buf = io.BytesIO()
    image.save(buf, fmt)
    write_atomic(dst, buf.getvalue())


def is_done(path: Path) -> bool:
    """Whether `path` is a whole image: there, not empty, and read to its end."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        from PIL import Image

        with Image.open(path) as im:
            im.load()
        return True
    except Exception:  # noqa: BLE001 - any failure to read means not done
        return False


def endpoint(
    model: str,
    api_key: str | None,
    vertex_project: str | None = None,
    vertex_location: str = "global",
) -> tuple[str, dict[str, str]]:
    """The generateContent URL and headers, the API key in a header, never in the URL (where
    proxies and logs keep it). Vertex adds its bearer token per call."""
    headers = {"Content-Type": "application/json"}
    if vertex_project:
        host = (
            "aiplatform.googleapis.com"
            if vertex_location == "global"
            else f"{vertex_location}-aiplatform.googleapis.com"
        )
        url = (
            f"https://{host}/v1/projects/{vertex_project}/locations/{vertex_location}"
            f"/publishers/google/models/{model}:generateContent"
        )
        return url, headers
    if api_key:
        headers["x-goog-api-key"] = api_key
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers
