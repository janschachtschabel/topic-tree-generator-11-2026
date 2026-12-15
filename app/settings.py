"""Service configuration. Every setting comes from the environment (or `.env`) and has a default."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_ROUTER_PATH = "/api/v1/llm/router"
_HOSTNAME = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)

_LEGACY_ROUTE = "topic-tree-generator"

CommaList = Annotated[list[str], NoDecode]


class Settings(BaseSettings):
    """Runtime settings. See the configuration table in the design plan for the meaning of each value."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    service_id: str = "topic-tree"
    service_mode: Literal["auto", "bapi", "standalone"] = "auto"
    service_api_keys: CommaList = Field(default_factory=list)
    domain: str | None = None

    b_api_base_url: str = "https://b-api.staging.openeduhub.net"
    # Option 1: route at the b-api router; used first whenever it is set.
    b_api_route: str | None = Field(
        None,
        validation_alias=AliasChoices("b_api_route", "B_API_ROUTE", "LLM_MODEL", "llm_model"),
    )
    # Option 2: one model (e.g. gpt-6-luna) at its provider's endpoint /api/v1/llm/{provider}/; used when no route
    # is set. Providers of the gateway: openai, academiccloud (alias B_API_PROVIDER also accepts "router").
    b_api_model: str | None = None
    b_api_model_provider: Literal["openai", "academiccloud"] = "openai"
    b_api_delegation_header: str | None = None
    b_api_dev_key: SecretStr | None = None

    openai_base_url: str | None = None
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-6-luna"

    llm_param_family: Literal["common", "gpt5", "classic"] = "common"
    llm_reasoning_effort: Literal["none", "minimal", "low"] = "none"
    llm_output_mode: Literal["json_schema", "json_object", "prompt"] = "json_schema"
    llm_send_prompt_cache_key: Literal["auto", "true", "false"] = "auto"
    llm_timeout_seconds: float = Field(120, gt=0)
    llm_max_retries: int = Field(3, ge=0)
    llm_max_concurrency: int = Field(20, ge=1)

    # Hard operator cost-control caps enforced on every v2 request (cannot be exceeded by callers).
    max_tree_depth: int = Field(3, ge=1, le=4)
    max_nodes_per_level: int = Field(20, ge=2, le=20)

    # Retry count used by the frozen legacy endpoints (env name kept for backward compatibility).
    legacy_max_retries: int = Field(4, ge=0, validation_alias=AliasChoices("legacy_max_retries", "MAX_RETRIES"))

    request_timeout_seconds: float = Field(280, gt=0)
    web_concurrency: int = Field(2, ge=1)
    # Ports inside the container; Docker Compose publishes the same numbers on the host, so an alternative port for
    # several services on one host is a single change in `.env`.
    public_port: int = Field(8000, ge=1, le=65535)
    internal_port: int = Field(9000, ge=1, le=65535)

    ref_allowed_hosts: CommaList = Field(default_factory=list)
    ref_max_bytes: int = Field(10 * 1024 * 1024, gt=0)
    ref_timeout_seconds: float = Field(20, gt=0)
    items_inline_max: int = Field(500, ge=1)
    # Nodes of a caller-supplied tree (current_tree, folders), counted before any work on them.
    # Default: 10,000, or more when the shape caps allow larger generated trees (an answer must be refinable).
    max_input_nodes: int | None = Field(None, ge=1)  # always an int after validation
    # Upper bound for one request body (413 above it); generous enough for a large inline curriculum.
    max_request_bytes: int = Field(32 * 1024 * 1024, ge=1024)

    # Candidates of options.auto_metadata for an empty frame field: the bundled OEH vocabulary, or none at all
    # (then only a multi-valued frame offers candidates, e.g. from a customer's own vocabulary).
    auto_metadata_default_vocab: Literal["oeh", "none"] = "oeh"
    # Directory of the named context presets (`*.json`); empty means the presets bundled in app/presets/data.
    presets_dir: Path | None = None

    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "json"
    ui_enabled: bool = True

    @model_validator(mode="before")
    @classmethod
    def _apply_b_api_provider_alias(cls, values: object) -> object:
        if not isinstance(values, dict):
            return values
        has_explicit = any(k in values for k in ("b_api_model_provider", "B_API_MODEL_PROVIDER"))
        for alias in ("B_API_PROVIDER", "b_api_provider"):
            if alias in values:
                raw = values[alias]
                norm = raw.strip().lower() if isinstance(raw, str) else None
                invalid = not isinstance(raw, str) and raw is not None
                if invalid or (norm and norm not in {"router", "openai", "academiccloud"}):
                    values = {**values, "b_api_model_provider": raw}
                elif not has_explicit and norm in {"openai", "academiccloud"}:
                    values = {**values, "b_api_model_provider": norm}
                break
        return values

    @field_validator(
        "b_api_route",
        "b_api_delegation_header",
        "b_api_dev_key",
        "b_api_model",
        "openai_base_url",
        "openai_api_key",
        "domain",
        "presets_dir",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("b_api_model_provider", mode="before")
    @classmethod
    def _normalize_provider(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return "openai"
        return value

    @field_validator("domain")
    @classmethod
    def _validate_domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        host = value.strip()
        if len(host) > 253 or not _HOSTNAME.match(host):
            raise ValueError(
                f"DOMAIN must be a bare hostname without scheme, path, or port (e.g. 'trees.example.de'), got {value!r}"
            )
        return host

    @field_validator("service_api_keys", "ref_allowed_hosts", mode="before")
    @classmethod
    def _split_comma_list(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @field_validator("b_api_base_url")
    @classmethod
    def _strip_router_path(cls, value: str) -> str:
        # Older deployments configured the full router URL; accept both forms.
        value = value.rstrip("/")
        value = value.removesuffix(_ROUTER_PATH)
        return value

    @model_validator(mode="after")
    def _distinct_ports(self) -> Self:
        if self.public_port == self.internal_port:
            raise ValueError(f"PUBLIC_PORT and INTERNAL_PORT must differ (both are {self.public_port})")
        return self

    @model_validator(mode="after")
    def _default_input_nodes(self) -> Self:
        if self.max_input_nodes is None:
            largest = sum(self.max_nodes_per_level**level for level in range(1, self.max_tree_depth + 1))
            self.max_input_nodes = max(10_000, largest)
        return self

    @property
    def legacy_route(self) -> str:
        """Route of the frozen legacy endpoints: unchanged default when B_API_ROUTE is not set."""
        return self.b_api_route or _LEGACY_ROUTE

    @property
    def b_api_router_url(self) -> str:
        """Router URL of the frozen legacy endpoints (always the router)."""
        return f"{self.b_api_base_url}{_ROUTER_PATH}/"

    @property
    def b_api_model_url(self) -> str:
        """Provider endpoint of the b-api for a single model (OpenAI-compatible, /chat/completions is appended)."""
        return f"{self.b_api_base_url}/api/v1/llm/{self.b_api_model_provider}/"


@lru_cache
def get_settings() -> Settings:
    return Settings()
