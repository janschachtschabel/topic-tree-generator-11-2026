"""Named deployment contexts ("presets"): frame, hints and a recommended shape under one name.

A preset is a JSON file in the presets directory; its name is the file name without `.json`. A request picks one with
`preset`, and every value the request (or, on refine, the recorded generation) does not set comes from it. This is how
a platform gives the service its context (school, university, a company, …) without anything school-specific being
built into the code: the bundled presets only reproduce the shape rules that used to be keyword matches.

A broken preset file stops loading instead of being skipped, so a typo cannot silently empty a context.
"""

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.schemas.request_parts import PRESET_NAME_PATTERN as NAME_PATTERN
from app.schemas.request_parts import Frame, Shape

BUNDLED_DIR = Path(__file__).parent / "data"
_NAME = re.compile(NAME_PATTERN)


class PresetError(ValueError):
    """A preset directory or file that cannot be used."""


class PresetHints(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context: str | None = Field(None, max_length=2000)
    order: str | None = Field(None, max_length=200)


class Preset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200, description="Name for people")
    description: str = Field("", max_length=2000, description="What the preset is for (for people, not the LLM)")
    frame: Frame = Field(default_factory=Frame)
    hints: PresetHints = Field(default_factory=PresetHints)
    shape: Shape | None = None


def _unknown_keys(raw: Any, parsed: Any, path: str = "") -> list[str]:
    """Keys in `raw` that the parsed model dropped (nested request models ignore unknown keys)."""
    if not isinstance(raw, dict) or not isinstance(parsed, dict):
        return []
    found: list[str] = []
    for key, value in raw.items():
        where = f"{path}.{key}" if path else key
        if key not in parsed:
            found.append(where)
        else:
            found.extend(_unknown_keys(value, parsed[key], where))
    return found


def _load_file(path: Path) -> Preset:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        preset = Preset.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValidationError) as error:
        raise PresetError(f"Preset {path.name}: {error}") from error
    # Labels map URIs, so their keys are data, not field names.
    parsed = preset.model_dump(exclude_unset=True)
    if isinstance(parsed.get("frame"), dict) and "labels" in parsed["frame"]:
        parsed["frame"]["labels"] = raw["frame"]["labels"]
    unknown = _unknown_keys(raw, parsed)
    if unknown:
        raise PresetError(f"Preset {path.name}: unbekannte Felder {', '.join(unknown)}")
    return preset


@cache
def load_presets(directory: Path) -> dict[str, Preset]:
    """All presets of `directory` by name; raises PresetError for a missing directory or any unusable file."""
    if not directory.is_dir():
        raise PresetError(f"Preset-Verzeichnis fehlt: {directory}")
    presets: dict[str, Preset] = {}
    for path in sorted(directory.glob("*.json")):
        if not _NAME.match(path.stem):
            raise PresetError(f"Preset {path.name}: Dateiname muss {NAME_PATTERN} entsprechen")
        presets[path.stem] = _load_file(path)
    return presets


def presets_in(directory: Path | None) -> dict[str, Preset]:
    """The presets of the configured directory (`PRESETS_DIR`), or the bundled ones when none is set."""
    return load_presets(directory or BUNDLED_DIR)
