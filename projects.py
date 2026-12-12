"""Projects: the editing side of the library, kept out of the asset database.

A project is a small tree — episode, act, scene, clip — with references to
assets rather than copies of them, so a clip is "this take, from here to there".
None of that belongs in ComfyUI's ``assets`` table: the tree is read and written
whole, it has no meaning without its project, and an asset that gets archived
must not take a project down with it.

So the tree lives in one JSON file next to the user directory, written
atomically: a project is either the version you saved or the version you had
before, never half of each. The store keeps a revision per project, so two open
tabs cannot silently overwrite each other.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import time
import uuid
from typing import Any

from aiohttp import web

ROUTE_PREFIX = "/waxa/projects"

SCHEMA = 1

EPISODE_KINDS = ("episode", "movie", "mv", "trailer", "special")
RESOURCE_KINDS = ("setting", "storyboard", "promo", "voice", "sfx", "ost")
# 设定图 / 分镜图 share one taxonomy: what the picture is *for*, not what it is.
RESOURCE_CATEGORIES = (
    "character",
    "scene",
    "prop",
    "style",
    "shot",
    "action",
    "brand",
    "other",
)

# Anything bigger is a symptom (a loop gone wrong, a paste), not an edit.
LIMITS = {
    "episodes": 200,
    "acts": 200,
    "scenes": 200,
    "clips": 500,
    "resources": 500,
    "refs": 40,
    "asset_ids": 60,
    "tags": 40,
    "text": 2000,
    "name": 200,
}

_LOCK = threading.Lock()
_ROUTES_REGISTERED = False


# --------------------------------------------------------------------------- paths


def projects_path() -> str:
    """Where the tree file lives. ``WAXA_PROJECTS_FILE`` is the test hook."""
    override = os.environ.get("WAXA_PROJECTS_FILE")
    if override:
        return os.path.abspath(override)
    try:
        import folder_paths

        base = folder_paths.get_user_directory()
    except Exception:  # noqa: BLE001 - standalone use (tests, tooling)
        base = os.path.expanduser("~")
    return os.path.join(os.path.abspath(base), "waxa", "projects.json")


# --------------------------------------------------------------------------- helpers


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _text(value: Any, limit: int = None) -> str:
    if value is None:
        return ""
    text = value if isinstance(value, str) else str(value)
    limit = limit or LIMITS["text"]
    return text.strip()[:limit]


def _int(value: Any, default: int = 0, low: int = 0, high: int = 10**9) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return default


def _id_list(value: Any, limit: int = None) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    for item in value[: limit or LIMITS["asset_ids"]]:
        text = _text(item, 64)
        if text and text not in out:
            out.append(text)
    return out


def _tags(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [part for part in value.replace("，", ",").split(",")]
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    for item in value[: LIMITS["tags"]]:
        text = _text(item, 40)
        if text and text not in out:
            out.append(text)
    return out


# --------------------------------------------------------------------- normalising


def _normalise_clip(raw: Any, order: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    asset_id = _text(raw.get("asset_id"), 64)
    if not asset_id:
        return None
    # A clip is a window on one video: in and out are seconds, and out may be
    # open (null) meaning "to the end of the take".
    start = _float(raw.get("in_sec"))
    end_raw = raw.get("out_sec")
    end = None if end_raw in (None, "") else _float(end_raw)
    if end is not None and end <= start:
        end = None
    return {
        "id": _text(raw.get("id"), 64) or _new_id("clp"),
        "order": _int(raw.get("order"), order, 1, 100000),
        "name": _text(raw.get("name"), LIMITS["name"]),
        "asset_id": asset_id,
        # Null means "whatever the set's main take is right now": the project
        # follows the best version unless someone pins one.
        "version_id": _text(raw.get("version_id"), 64) or None,
        "in_sec": start,
        "out_sec": end,
        "refs": _id_list(raw.get("refs"), LIMITS["refs"]),
        "note": _text(raw.get("note")),
    }


def _normalise_scene(raw: Any, order: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    clips = []
    for index, item in enumerate((raw.get("clips") or [])[: LIMITS["clips"]], start=1):
        clip = _normalise_clip(item, index)
        if clip:
            clips.append(clip)
    return {
        "id": _text(raw.get("id"), 64) or _new_id("scn"),
        "order": _int(raw.get("order"), order, 1, 100000),
        "name": _text(raw.get("name"), LIMITS["name"]),
        "clips": clips,
    }


def _normalise_act(raw: Any, order: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    scenes = []
    for index, item in enumerate((raw.get("scenes") or [])[: LIMITS["scenes"]], start=1):
        scene = _normalise_scene(item, index)
        if scene:
            scenes.append(scene)
    return {
        "id": _text(raw.get("id"), 64) or _new_id("act"),
        "order": _int(raw.get("order"), order, 1, 100000),
        "name": _text(raw.get("name"), LIMITS["name"]),
        "scenes": scenes,
    }


def _normalise_episode(raw: Any, order: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    kind = _text(raw.get("kind"), 16).lower()
    if kind not in EPISODE_KINDS:
        kind = "episode"
    acts = []
    for index, item in enumerate((raw.get("acts") or [])[: LIMITS["acts"]], start=1):
        act = _normalise_act(item, index)
        if act:
            acts.append(act)
    return {
        "id": _text(raw.get("id"), 64) or _new_id("ep"),
        "kind": kind,
        "order": _int(raw.get("order"), order, 1, 100000),
        "name": _text(raw.get("name"), LIMITS["name"]),
        "number": _int(raw.get("number"), order, 0, 100000),
        "acts": acts,
    }


def _normalise_resource(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    kind = _text(raw.get("kind"), 16).lower()
    if kind not in RESOURCE_KINDS:
        kind = "setting"
    category = _text(raw.get("category"), 24).lower()
    if category not in RESOURCE_CATEGORIES:
        category = "other"
    asset_ids = _id_list(raw.get("asset_ids"))
    asset_id = _text(raw.get("asset_id"), 64)
    if asset_id and asset_id not in asset_ids:
        asset_ids.insert(0, asset_id)
    if not asset_ids:
        return None
    return {
        "id": _text(raw.get("id"), 64) or _new_id("res"),
        "kind": kind,
        "category": category,
        "name": _text(raw.get("name"), LIMITS["name"]),
        "asset_ids": asset_ids,
        "version_id": _text(raw.get("version_id"), 64) or None,
        "episode_id": _text(raw.get("episode_id"), 64) or None,
        "note": _text(raw.get("note")),
        "tags": _tags(raw.get("tags")),
    }


def normalise_project(raw: Any, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Rebuild one project from whatever the client sent.

    Unknown keys are dropped rather than stored: the file is written by this
    module and read by the editor, so anything else is a bug on one side or the
    other, and silently keeping it would hide which.
    """
    source = raw if isinstance(raw, dict) else {}
    base = existing or {}
    episodes = []
    for index, item in enumerate(
        (source.get("episodes") or [])[: LIMITS["episodes"]], start=1
    ):
        episode = _normalise_episode(item, index)
        if episode:
            episodes.append(episode)
    resources = []
    for item in (source.get("resources") or [])[: LIMITS["resources"]]:
        resource = _normalise_resource(item)
        if resource:
            resources.append(resource)
    now = _now()
    return {
        "id": _text(source.get("id"), 64) or base.get("id") or _new_id("prj"),
        "name": _text(source.get("name"), LIMITS["name"]),
        "description": _text(source.get("description")),
        "tags": _tags(source.get("tags")),
        "created_at": base.get("created_at") or now,
        "updated_at": now,
        "rev": _int(base.get("rev"), 0, 0) + 1,
        "episodes": episodes,
        "resources": resources,
    }


def project_summary(project: dict[str, Any]) -> dict[str, Any]:
    clips = 0
    scenes = 0
    acts = 0
    for episode in project.get("episodes") or []:
        acts += len(episode.get("acts") or [])
        for act in episode.get("acts") or []:
            scenes += len(act.get("scenes") or [])
            for scene in act.get("scenes") or []:
                clips += len(scene.get("clips") or [])
    return {
        "id": project.get("id"),
        "name": project.get("name") or "",
        "description": project.get("description") or "",
        "tags": project.get("tags") or [],
        "updated_at": project.get("updated_at"),
        "created_at": project.get("created_at"),
        "rev": project.get("rev", 0),
        "episodes": len(project.get("episodes") or []),
        "acts": acts,
        "scenes": scenes,
        "clips": clips,
        "resources": len(project.get("resources") or []),
    }


# ------------------------------------------------------------------------- the file


def _empty_store() -> dict[str, Any]:
    return {"schema": SCHEMA, "projects": []}


def _read_store(path: str) -> dict[str, Any]:
    if not os.path.exists(path):
        return _empty_store()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        # Keep the broken file instead of overwriting it: it is the only copy of
        # whatever the user had, and a rename costs nothing.
        broken = f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(path, broken)
        except OSError:
            pass
        return _empty_store()
    if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
        return _empty_store()
    return data


def _write_store(path: str, data: dict[str, Any]) -> None:
    """Replace the file in one step: tmp in the same directory, then rename."""
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    handle, tmp = tempfile.mkstemp(prefix=".projects-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=1)
            stream.flush()
            os.fsync(stream.fileno())
        # One generation of history, cheap insurance against a bad save.
        if os.path.exists(path):
            try:
                with open(path, "rb") as source, open(f"{path}.bak", "wb") as backup:
                    backup.write(source.read())
            except OSError:
                pass
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------- store facade


def list_projects() -> dict[str, Any]:
    path = projects_path()
    with _LOCK:
        store = _read_store(path)
    return {
        "projects": [project_summary(item) for item in store.get("projects") or []],
        "file": path,
    }


def get_project(project_id: str) -> dict[str, Any] | None:
    if not project_id:
        return None
    path = projects_path()
    with _LOCK:
        store = _read_store(path)
    for project in store.get("projects") or []:
        if project.get("id") == project_id:
            return project
    return None


def create_project(payload: dict[str, Any]) -> dict[str, Any]:
    path = projects_path()
    with _LOCK:
        store = _read_store(path)
        project = normalise_project(payload)
        store.setdefault("projects", []).append(project)
        store["schema"] = SCHEMA
        _write_store(path, store)
    return project


def save_project(project_id: str, payload: dict[str, Any], rev: Any) -> dict[str, Any]:
    """Replace one project's tree. ``rev`` guards against two tabs overwriting.

    Passing no rev means "I am the only editor": an explicit 0 would refuse to
    save anything that already exists.
    """
    path = projects_path()
    with _LOCK:
        store = _read_store(path)
        projects = store.setdefault("projects", [])
        for index, existing in enumerate(projects):
            if existing.get("id") != project_id:
                continue
            if rev is not None and str(rev) != "" and _int(rev, -1) != _int(
                existing.get("rev"), 0
            ):
                raise ValueError(
                    f"revision mismatch: expected {existing.get('rev')}, got {rev}"
                )
            merged = dict(payload or {})
            merged["id"] = project_id
            project = normalise_project(merged, existing)
            projects[index] = project
            store["schema"] = SCHEMA
            _write_store(path, store)
            return project
    raise KeyError(project_id)


def delete_project(project_id: str) -> bool:
    path = projects_path()
    with _LOCK:
        store = _read_store(path)
        projects = store.get("projects") or []
        kept = [item for item in projects if item.get("id") != project_id]
        if len(kept) == len(projects):
            return False
        store["projects"] = kept
        _write_store(path, store)
    return True


def project_clip_ids(project: dict[str, Any]) -> list[str]:
    """Every asset a project points at, for health checks and previews."""
    ids: list[str] = []
    for episode in project.get("episodes") or []:
        for act in episode.get("acts") or []:
            for scene in act.get("scenes") or []:
                for clip in scene.get("clips") or []:
                    for key in ("asset_id", "version_id"):
                        value = clip.get(key)
                        if value and value not in ids:
                            ids.append(value)
    for resource in project.get("resources") or []:
        for value in resource.get("asset_ids") or []:
            if value and value not in ids:
                ids.append(value)
    return ids


def copy_project(project: dict[str, Any]) -> dict[str, Any]:
    """A detached copy, so callers cannot mutate the stored tree."""
    return copy.deepcopy(project)


# ---------------------------------------------------------------------------- routes


async def projects_list(_request: web.Request) -> web.Response:
    return web.json_response(list_projects(), headers={"Cache-Control": "no-store"})


async def project_get(request: web.Request) -> web.Response:
    project_id = request.query.get("id") or ""
    project = get_project(project_id)
    if project is None:
        return web.json_response({"error": "project_not_found"}, status=404)
    return web.json_response(project, headers={"Cache-Control": "no-store"})


async def project_create(request: web.Request) -> web.Response:
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    try:
        project = create_project(payload if isinstance(payload, dict) else {})
    except OSError as error:
        return web.json_response({"error": "write_failed", "message": str(error)}, status=500)
    return web.json_response(project, status=201, headers={"Cache-Control": "no-store"})


async def project_save(request: web.Request) -> web.Response:
    try:
        payload = await request.json()
    except ValueError:
        return web.json_response({"error": "invalid_json"}, status=400)
    if not isinstance(payload, dict):
        return web.json_response({"error": "invalid_json"}, status=400)
    project_id = str(payload.get("id") or "")
    tree = payload.get("project") if isinstance(payload.get("project"), dict) else payload
    if not project_id:
        return web.json_response({"error": "id_required"}, status=400)
    try:
        project = save_project(project_id, tree, payload.get("rev"))
    except KeyError:
        return web.json_response({"error": "project_not_found"}, status=404)
    except ValueError as error:
        return web.json_response({"error": "revision_mismatch", "message": str(error)}, status=409)
    except OSError as error:
        return web.json_response({"error": "write_failed", "message": str(error)}, status=500)
    return web.json_response(project, headers={"Cache-Control": "no-store"})


async def project_delete(request: web.Request) -> web.Response:
    project_id = request.query.get("id") or ""
    if not project_id:
        return web.json_response({"error": "id_required"}, status=400)
    removed = delete_project(project_id)
    if not removed:
        return web.json_response({"error": "project_not_found"}, status=404)
    return web.json_response({"deleted": project_id}, headers={"Cache-Control": "no-store"})


PROJECT_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Waxa 项目</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none' stroke='%23008E59' stroke-width='1.6' stroke-linejoin='round'%3E%3Crect x='1.5' y='3' width='13' height='10' rx='1.6'/%3E%3Cpath d='M1.5 6.2h13M5.2 3v10M10.8 3v10'/%3E%3C/svg%3E">
<link rel="stylesheet" href="/waxa/static/waxa_project_v070.css">
</head>
<body>
<div id="app" class="waxa-prj-app"></div>
<script type="module" src="/waxa/static/waxa_project_v070.js"></script>
</body>
</html>
"""


async def projects_page(_request: web.Request) -> web.Response:
    """The project workspace as a page of its own, like /waxa/assets."""
    return web.Response(
        text=PROJECT_PAGE,
        content_type="text/html",
        headers={"Cache-Control": "no-store"},
    )


def register_routes() -> None:
    global _ROUTES_REGISTERED
    if _ROUTES_REGISTERED or os.environ.get("WAXA_DISABLE_ROUTES") == "1":
        return
    try:
        from server import PromptServer
    except Exception:  # noqa: BLE001 - not running inside ComfyUI
        return
    routes = PromptServer.instance.routes
    # The page owns the bare path; the JSON list sits one level down so the two
    # cannot fight over the same URL.
    routes.get(f"{ROUTE_PREFIX}")(projects_page)
    routes.get(f"{ROUTE_PREFIX}/list")(projects_list)
    routes.get(f"{ROUTE_PREFIX}/get")(project_get)
    routes.post(f"{ROUTE_PREFIX}/create")(project_create)
    routes.post(f"{ROUTE_PREFIX}/save")(project_save)
    routes.post(f"{ROUTE_PREFIX}/delete")(project_delete)
    _ROUTES_REGISTERED = True


register_routes()
