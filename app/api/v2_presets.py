"""GET /v2/presets: the named deployment contexts a request can pick with `preset`."""

from typing import Annotated, Any

from fastapi import APIRouter, Request, Security
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.context.caller import resolve_caller
from app.presets import Preset, presets_in
from app.settings import get_settings

router = APIRouter()
_bearer = HTTPBearer(auto_error=False, description="Delegations-Token der b-api oder Dienst-Schlüssel")
_ERROR = {"content": {"application/json": {"example": {"error": {"code": "…", "message": "…", "trace_id": "…"}}}}}


class PresetOut(BaseModel):
    id: str = Field(description="Wert für `preset` in POST /v2/topic-tree (Dateiname ohne .json)")
    name: str = Field(description="Bezeichnung für Menschen")
    description: str = Field(description="Wofür der Einsatzkontext gedacht ist")
    frame: dict[str, Any] = Field(description="Rahmen, den das Preset vorgibt (nur gesetzte Felder)")
    hints: dict[str, Any] = Field(description="Hinweise, die das Preset vorgibt (context, order)")
    shape: dict[str, Any] | None = Field(None, description="Empfohlene Form; fehlt, wenn das Preset keine nennt")


class PresetsResponse(BaseModel):
    presets: list[PresetOut] = Field(description="Alle Einsatzkontexte des Dienstes, nach id sortiert")


def _out(preset_id: str, preset: Preset) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": preset_id,
        "name": preset.name,
        "description": preset.description,
        "frame": preset.frame.model_dump(mode="json", exclude_unset=True),
        "hints": preset.hints.model_dump(mode="json", exclude_unset=True),
    }
    if preset.shape is not None:
        out["shape"] = preset.shape.model_dump(mode="json", exclude_unset=True)
    return out


@router.get(
    "/v2/presets",
    summary="Einsatzkontexte auflisten",
    description="Die benannten Einsatzkontexte des Dienstes (`PRESETS_DIR`). Ihre `id` wählt einer im Feld `preset` "
    "von POST /v2/topic-tree; das Preset füllt dann `frame`, `hints.context`, das Ordnungsprinzip und die "
    "empfohlene Form, soweit die Anfrage sie nicht selbst setzt (bei Eingaben mit eigener Struktur: Tiefe aus der "
    "Eingabe, Ordnungsprinzip nur als Empfehlung). Zugang wie bei POST /v2/topic-tree; hinter der b-api prüft die "
    "b-api das Delegations-Token, der Dienst selbst nur dessen Form (die Liste ist nicht vertraulich).",
    tags=["Themenbaum v2"],
    response_class=JSONResponse,
    responses={
        200: {"model": PresetsResponse, "description": "Einsatzkontexte"},
        401: {"description": "Fehlende oder ungültige Anmeldung", **_ERROR},
    },
)
async def list_presets(
    request: Request, _: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)] = None
) -> JSONResponse:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    resolve_caller(request.headers, settings)  # same access rule as POST; the b-api validates bdt_ tokens
    presets = presets_in(settings.presets_dir)
    return JSONResponse({"presets": [_out(preset_id, presets[preset_id]) for preset_id in sorted(presets)]})
