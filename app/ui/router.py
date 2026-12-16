"""Routes for the optional built-in test UI (`/ui/`). Hidden from OpenAPI and disabled when `UI_ENABLED=false`."""

import hashlib
import re
from functools import cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

from app.pipeline.effective import recommended_shape
from app.presets import Preset, presets_in
from app.schemas.request_v2 import TopicTreeRequestV2
from app.settings import Settings, get_settings
from app.ui.presets import PRESETS
from app.version import service_version
from app.vocab.labels import scheme_options

_STATIC = Path(__file__).parent / "static"
_ASSETS: dict[str, str] = {
    "styles.css": "text/css; charset=utf-8",
    "i18n.js": "application/javascript; charset=utf-8",
    "parsers.js": "application/javascript; charset=utf-8",
    "payload.js": "application/javascript; charset=utf-8",
    "tree.js": "application/javascript; charset=utf-8",
    "changes.js": "application/javascript; charset=utf-8",
    "result.js": "application/javascript; charset=utf-8",
    "presetitems.js": "application/javascript; charset=utf-8",
    "ctxhints.js": "application/javascript; charset=utf-8",
    "chips.js": "application/javascript; charset=utf-8",
    "form.js": "application/javascript; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "base.js": "application/javascript; charset=utf-8",
    "boot.js": "application/javascript; charset=utf-8",
}

router = APIRouter(include_in_schema=False)
# Revalidate on every load: after an update the page and its scripts must never mix versions (test UI, ~160 KB).
_NO_CACHE = {"Cache-Control": "no-cache"}


_ASSET_LINK = re.compile(r'(/ui/assets/([\w.]+))"')


@cache
def _versioned_index() -> str:
    """index.html with every asset linked as `?v=<content hash>`.

    no-cache alone does not reach copies a browser cached before it was sent (heuristic freshness); a new URL per
    file content makes such copies unreachable, so page and scripts can never come from different versions.
    Computed once per process: the files only change with a new image (a restart).
    """

    def link(match: re.Match[str]) -> str:
        name = match.group(2)
        if name not in _ASSETS:
            return match.group(0)
        digest = hashlib.sha256((_STATIC / name).read_bytes()).hexdigest()[:12]
        return f'{match.group(1)}?v={digest}"'

    return _ASSET_LINK.sub(link, (_STATIC / "index.html").read_text(encoding="utf-8"))


# A plain topic request: the case in which a preset's shape applies (structure inputs keep their own).
_PLAIN_TOPIC = TopicTreeRequestV2(mode="create", use_case="topic", topic="-")


def _context_shape(preset: Preset, settings: Settings) -> dict | None:
    """The shape the service applies for this preset (neutral fill-in, operator caps), or None if it sets none."""
    if preset.shape is None:
        return None
    return recommended_shape(_PLAIN_TOPIC, settings, preset).model_dump(exclude_none=True)


@router.get("/ui")
async def ui_redirect() -> RedirectResponse:
    return RedirectResponse(url="/ui/", status_code=307)


@router.get("/ui/")
async def ui_index() -> HTMLResponse:
    return HTMLResponse(_versioned_index(), headers=_NO_CACHE)


@router.get("/ui/assets/{name}")
async def ui_asset(name: str) -> FileResponse:
    media_type = _ASSETS.get(name)
    if media_type is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(_STATIC / name, media_type=media_type, headers=_NO_CACHE)


@router.get("/ui/presets")
async def ui_presets(request: Request) -> JSONResponse:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return JSONResponse(
        headers=_NO_CACHE,
        content={
            "version": service_version(),
            "limits": {
                "max_tree_depth": settings.max_tree_depth,
                "max_nodes_per_level": settings.max_nodes_per_level,
            },
            "presets": PRESETS,
            # Deployment contexts of POST /v2/topic-tree (`preset`), not the request examples above.
            "contexts": [
                {
                    "id": preset_id,
                    "name": preset.name,
                    "description": preset.description,
                    # What the preset fills where the form leaves a field empty (shown as placeholders).
                    "frame": preset.frame.model_dump(exclude_none=True, exclude_defaults=True),
                    "hints": preset.hints.model_dump(exclude_none=True),
                    "shape": _context_shape(preset, settings),
                }
                for preset_id, preset in sorted(presets_in(settings.presets_dir).items())
            ],
            "vocabs": {
                "discipline": scheme_options("discipline"),
                "hochschulfaechersystematik": scheme_options("hochschulfaechersystematik", max_depth=2),
                "educationalContext": scheme_options("educationalContext"),
                "intendedEndUserRole": scheme_options("intendedEndUserRole"),
            },
        },
    )
