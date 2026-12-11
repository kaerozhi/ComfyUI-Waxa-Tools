"""Stitch selected images into one sheet.

Built for the "nine-grid" case: pick a handful of outputs in the asset manager,
get one image you can post. Cells share one size, images are letterboxed (no
cropping by default) on a solid background, and every cell can carry its asset
title.

Three limits are deliberate:

* nine images — past that a thumbnail on any feed is unreadable, and 3x3 is the
  shape people already know from WeChat;
* one shared cell size — mixed portrait/landscape always letterboxes rather
  than cropping, so nothing silently disappears;
* a canvas budget — a 16k x 16k sheet is a gigabyte of RGB inside Pillow and
  will not survive a modest machine.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import sqlite3
import time
from typing import Any

from aiohttp import web
from PIL import Image, ImageColor, ImageDraw, ImageFont

_ROUTES_REGISTERED = False

MAX_IMAGES = 9
DEFAULT_CELL_LIMIT = 1400  # longest cell edge, before the canvas budget
MAX_CANVAS_PIXELS = 64_000_000  # ~256 MB as RGB
OUTPUT_SUBDIR = "waxa_montage"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
FONT_CANDIDATES = (
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "msyh.ttc"),
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "msyhbd.ttc"),
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "simhei.ttf"),
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


# ------------------------------------------------------------------ asset lookup


def _db_path() -> str:
    try:  # inside ComfyUI this module is imported as part of the package
        from .assets_query import _assets_db_path
    except ImportError:  # standalone import (tests, scripts)
        from assets_query import _assets_db_path

    return _assets_db_path()


def _output_dir() -> str:
    import folder_paths

    return os.path.abspath(folder_paths.get_output_directory())


def _asset_rows(ids: list[str]) -> dict[str, dict[str, Any]]:
    """id -> {path, name, title} for every id that still exists in the library."""
    db_path = _db_path()
    if not os.path.exists(db_path):
        return {}
    con = sqlite3.connect(
        f"file:{db_path}?mode=ro", uri=True, timeout=15, check_same_thread=False
    )
    try:
        rows: dict[str, dict[str, Any]] = {}
        for asset_id in ids:
            row = con.execute(
                "select a.name, a.user_metadata, ac.path from assets a "
                "join asset_contents ac on ac.id = a.content_id where a.id = ?",
                (asset_id,),
            ).fetchone()
            if not row:
                continue
            metadata: dict[str, Any] = {}
            try:
                metadata = json.loads(row[1] or "{}") or {}
            except (TypeError, ValueError):
                metadata = {}
            title = str(metadata.get("waxa_title") or "").strip()
            rows[asset_id] = {
                "name": str(row[0] or ""),
                "path": str(row[2] or ""),
                "title": title,
            }
        return rows
    finally:
        con.close()


# ---------------------------------------------------------------------- layout


def _grid(count: int, mode: str, rows: int, cols: int) -> tuple[int, int]:
    """Rows and columns for the given count.

    ``auto`` follows the familiar shapes (4 -> 2x2, 9 -> 3x3); an explicit row
    count wins over an explicit column count when both are supplied.
    """
    if count <= 0:
        return 1, 1
    if mode == "rows" and rows > 0:
        return rows, max(1, math.ceil(count / rows))
    if mode == "cols" and cols > 0:
        cols = cols
        return max(1, math.ceil(count / cols)), cols
    cols = max(1, math.ceil(math.sqrt(count)))
    return max(1, math.ceil(count / cols)), cols


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _elide(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    if not text or max_width <= 0:
        return text
    if draw.textlength(text, font=font) <= max_width:
        return text
    ellipsis = "…"
    trimmed = text
    while trimmed and draw.textlength(trimmed + ellipsis, font=font) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + ellipsis) if trimmed else ellipsis


def _parse_background(value: str, transparent: bool) -> tuple[tuple[int, ...], str]:
    if transparent:
        return (0, 0, 0, 0), "RGBA"
    raw = (value or "#ffffff").strip()
    try:
        rgb = ImageColor.getrgb(raw)
    except ValueError:
        rgb = (255, 255, 255)
    return rgb[:3], "RGB"


def _text_color(fill: tuple[int, ...]) -> tuple[int, ...]:
    """Dark text on a light sheet, light text on a dark one."""
    r, g, b = (fill + (255, 255, 255))[:3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    return (32, 32, 32) if luma > 140 else (245, 245, 245)


def _cells(count, mode, rows, cols, images):
    """Pick row/column counts and a shared cell size that fits the budget."""
    rows, cols = _grid(count, mode, rows, cols)
    # A 4-image selection laid out as 1x4 would make every cell tiny; let the
    # grid grow when the requested shape cannot hold the count sensibly.
    while rows * cols < count:
        cols += 1
    widest = max(img.width for img in images)
    tallest = max(img.height for img in images)
    scale = min(1.0, DEFAULT_CELL_LIMIT / max(widest, tallest))
    cell_w = max(1, int(widest * scale))
    cell_h = max(1, int(tallest * scale))
    return rows, cols, cell_w, cell_h


def build_montage(
    items: list[dict[str, Any]],
    *,
    mode: str = "auto",
    rows: int = 0,
    cols: int = 0,
    gap: int = 0,
    background: str = "#ffffff",
    transparent: bool = False,
    fit: str = "contain",
    titles: bool = False,
    main_title: str = "",
) -> tuple[Image.Image, list[str]]:
    """Compose the sheet. Returns the image plus notes about skipped inputs."""
    notes: list[str] = []
    opened: list[tuple[Image.Image, str]] = []
    for item in items:
        try:
            img = Image.open(item["path"])
            img.load()
        except Exception as error:  # noqa: BLE001 - one bad file must not stop the sheet
            notes.append(f"{os.path.basename(item['path'])}: {error}")
            continue
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        opened.append((img, item.get("title") or ""))
    if not opened:
        raise ValueError("没有可用的图片。")

    rows, cols, cell_w, cell_h = _cells(
        len(opened), mode, rows, cols, [img for img, _ in opened]
    )
    gap = max(0, int(gap))

    title_font_size = max(14, min(48, int(cell_w * 0.045))) if titles else 0
    title_font = _font(title_font_size) if titles else None
    caption_h = int(title_font_size * 1.7) if titles else 0

    main_font_size = max(20, min(72, int((cols * cell_w) * 0.035))) if main_title else 0
    main_font = _font(main_font_size) if main_title else None
    main_h = int(main_font_size * 1.9) if main_title else 0

    total_w = cols * cell_w + gap * (cols + 1)
    total_h = rows * (cell_h + caption_h) + gap * (rows + 1) + main_h

    # Budget: shrink the whole sheet uniformly rather than refuse the job.
    if total_w * total_h > MAX_CANVAS_PIXELS:
        shrink = math.sqrt(MAX_CANVAS_PIXELS / float(total_w * total_h))
        cell_w = max(1, int(cell_w * shrink))
        cell_h = max(1, int(cell_h * shrink))
        caption_h = int(caption_h * shrink)
        main_h = int(main_h * shrink)
        title_font = _font(max(10, int(title_font_size * shrink))) if titles else None
        main_font = _font(max(12, int(main_font_size * shrink))) if main_title else None
        total_w = cols * cell_w + gap * (cols + 1)
        total_h = rows * (cell_h + caption_h) + gap * (rows + 1) + main_h
        notes.append("已按画布上限等比缩小。")

    fill, mode_name = _parse_background(background, transparent)
    ink = _text_color(fill) if mode_name == "RGB" else (32, 32, 32)
    sheet = Image.new(mode_name, (max(1, total_w), max(1, total_h)), fill)
    draw = ImageDraw.Draw(sheet)

    if main_title and main_font is not None:
        text = _elide(draw, main_title, main_font, total_w - gap * 2)
        width = draw.textlength(text, font=main_font)
        draw.text(
            ((total_w - width) / 2, gap + (main_h - main_font_size) / 2),
            text,
            font=main_font,
            fill=ink,
        )

    for index, (img, title) in enumerate(opened):
        row, col = divmod(index, cols)
        cell_x = gap + col * (cell_w + gap)
        cell_y = gap + main_h + row * (cell_h + caption_h + gap)
        box_w, box_h = cell_w, cell_h

        if fit == "cover":
            ratio = max(box_w / img.width, box_h / img.height)
        else:
            ratio = min(box_w / img.width, box_h / img.height)
        new_w = max(1, int(img.width * ratio))
        new_h = max(1, int(img.height * ratio))
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        offset_x = cell_x + (box_w - new_w) // 2
        offset_y = cell_y + (box_h - new_h) // 2
        if fit == "cover":
            # Crop the overflow inside the cell bounds.
            left = max(0, (new_w - box_w) // 2)
            top = max(0, (new_h - box_h) // 2)
            resized = resized.crop((left, top, left + box_w, top + box_h))
            offset_x, offset_y = cell_x, cell_y
        if mode_name == "RGBA" and resized.mode != "RGBA":
            resized = resized.convert("RGBA")
        if mode_name == "RGB" and resized.mode == "RGBA":
            resized = resized.convert("RGB")
        sheet.paste(resized, (offset_x, offset_y), resized if resized.mode == "RGBA" else None)

        if titles and caption_h and title_font is not None:
            text = _elide(draw, title, title_font, cell_w - 8)
            width = draw.textlength(text, font=title_font)
            draw.text(
                (cell_x + (cell_w - width) / 2, cell_y + box_h + (caption_h - title_font_size) / 2),
                text,
                font=title_font,
                fill=ink,
            )

    return sheet, notes


# ----------------------------------------------------------------------- output


def _save(sheet: Image.Image) -> dict[str, Any]:
    out_dir = os.path.join(_output_dir(), OUTPUT_SUBDIR)
    os.makedirs(out_dir, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    name = f"montage_{stamp}.png"
    path = os.path.join(out_dir, name)
    suffix = 1
    while os.path.exists(path):
        suffix += 1
        name = f"montage_{stamp}_{suffix}.png"
        path = os.path.join(out_dir, name)
    sheet.save(path, "PNG")
    return {
        "path": path,
        "filename": name,
        "subfolder": OUTPUT_SUBDIR,
        "width": sheet.width,
        "height": sheet.height,
    }


def _register(saved: dict[str, Any]) -> None:
    """Make the new sheet show up without waiting for a full library scan."""
    try:
        from app.assets.services.ingest import register_file_in_place
    except Exception:  # noqa: BLE001 - older ComfyUI; the next scan picks it up
        return
    try:
        result = register_file_in_place(
            saved["path"], saved["filename"], ["output"], "image/png"
        )
    except Exception as error:  # noqa: BLE001 - never fail the request over indexing
        print(f"[waxa-tools] montage indexing skipped: {error}")
        return
    asset_id = getattr(getattr(result, "asset", None), "id", None)
    if asset_id:
        _strip_upload_tag(str(asset_id))


def _strip_upload_tag(asset_id: str) -> None:
    """``register_file_in_place`` is for uploads; a montage is an output."""
    try:
        from sqlalchemy import text

        from app.database.db import create_session
    except Exception:  # noqa: BLE001
        return
    try:
        with create_session() as session:
            session.execute(
                text(
                    "delete from asset_tags where tag_name = 'uploaded' "
                    "and asset_id = :id"
                ),
                {"id": asset_id},
            )
            session.commit()
    except Exception as error:  # noqa: BLE001
        print(f"[waxa-tools] montage tag cleanup skipped: {error}")


# ----------------------------------------------------------------------- routes


async def compose(request: web.Request) -> web.Response:
    try:
        payload = await request.json()
    except ValueError:
        return web.json_response({"error": "invalid_json"}, status=400)

    ids = [str(value) for value in (payload.get("ids") or []) if value]
    if len(ids) < 2:
        return web.json_response(
            {"error": "need_two", "message": "至少要选择两张图片。"}, status=400
        )
    if len(ids) > MAX_IMAGES:
        return web.json_response(
            {
                "error": "too_many",
                "message": f"最多 {MAX_IMAGES} 张，当前选了 {len(ids)} 张。",
            },
            status=400,
        )

    rows = _asset_rows(ids)
    items = []
    skipped = []
    for asset_id in ids:
        row = rows.get(asset_id)
        if not row or not row["path"] or not os.path.isfile(row["path"]):
            skipped.append(asset_id)
            continue
        if os.path.splitext(row["path"])[1].lower() not in IMAGE_EXTENSIONS:
            skipped.append(asset_id)
            continue
        items.append(row)
    if not items:
        return web.json_response(
            {"error": "no_images", "message": "选中的资产里没有可用的图片。"},
            status=400,
        )

    layout = payload.get("layout") or {}
    try:
        sheet, notes = await asyncio.to_thread(
            build_montage,
            items,
            mode=str(layout.get("mode") or "auto"),
            rows=int(layout.get("rows") or 0),
            cols=int(layout.get("cols") or 0),
            gap=int(payload.get("gap") or 0),
            background=str(payload.get("background") or "#ffffff"),
            transparent=bool(payload.get("transparent")),
            fit="cover" if payload.get("fit") == "cover" else "contain",
            titles=bool(payload.get("titles")),
            main_title=str(payload.get("main_title") or "").strip(),
        )
    except ValueError as error:
        return web.json_response({"error": "bad_input", "message": str(error)}, status=400)
    except Exception as error:  # noqa: BLE001 - HTTP boundary
        import traceback

        traceback.print_exc()
        return web.json_response(
            {"error": "internal_error", "message": f"拼接失败：{error}"}, status=500
        )

    try:
        saved = await asyncio.to_thread(_save, sheet)
    except Exception as error:  # noqa: BLE001 - HTTP boundary
        return web.json_response(
            {"error": "write_failed", "message": f"写入文件失败：{error}"}, status=500
        )
    await asyncio.to_thread(_register, saved)

    return web.json_response(
        {
            "ok": True,
            "count": len(items),
            "skipped": skipped,
            "notes": notes,
            **saved,
        },
        headers={"Cache-Control": "no-store"},
    )


def register_routes() -> None:
    global _ROUTES_REGISTERED
    if _ROUTES_REGISTERED or os.environ.get("WAXA_DISABLE_ROUTES") == "1":
        return
    try:
        from server import PromptServer
    except Exception as error:  # noqa: BLE001 - only reached outside ComfyUI
        print(f"[waxa-tools] montage routes not registered: {error}")
        return
    instance = getattr(PromptServer, "instance", None)
    routes = getattr(instance, "routes", None) if instance else None
    if routes is None:
        return
    routes.post("/waxa/montage")(compose)
    _ROUTES_REGISTERED = True


register_routes()

__all__ = ["register_routes", "build_montage"]
