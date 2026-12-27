"""Choosing a model by name: models.toml.

    default = "opus"

    [models.opus]
    provider = "anthropic"
    model = "claude-opus-5-5"
    effort = "low"

    [models.llama-8b]
    provider = "openrouter"
    model = "meta-llama/llama-3.1-8b-instruct"

    [models.local-llama]
    provider = "ollama"
    model = "llama3.2:latest"

`make_model("llama-8b")` builds that model; `make_model()` builds the
default. A name can also be written inline as "provider:model", e.g.
"openrouter:mistralai/mistral-small-3.2-24b-instruct", for a one-off run
without editing the file.

The file holds names only, never keys: keys stay in .env. It is found by
looking in the current folder, then each parent, so the CLIs work from the
repo root or a project folder. With no file, the built-in default is
Opus 5.5 at low effort, the model every result so far used.

Profile keys:
    provider         "anthropic", "openrouter" or "ollama" (required)
    model            the provider's model id (required)
    effort           anthropic only: low/medium/high/xhigh/max; leave it out
                     to send none
    max_tokens       reply length cap
    data_collection  openrouter only: "deny" (default) or "allow"
    zdr              openrouter only: true = zero-data-retention endpoints only
    base_url         ollama only: the server (default http://localhost:11434/v1)
    allow_cloud      ollama only: true lets an Ollama cloud model (tag ending
                     in "cloud") send prompts to ollama.com; default false
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast, get_args

from .model import (
    MODEL_ID,
    OLLAMA_URL,
    ClaudeModel,
    DataCollection,
    Effort,
    Model,
    OllamaModel,
    OpenRouterModel,
    is_ollama_cloud,
)

CONFIG_NAME = "models.toml"
Provider = Literal["anthropic", "openrouter", "ollama"]
PROVIDERS: tuple[str, ...] = get_args(Provider)
COMMON_KEYS = {"provider", "model", "max_tokens"}
PROVIDER_KEYS: dict[str, set[str]] = {
    "anthropic": COMMON_KEYS | {"effort"},
    "openrouter": COMMON_KEYS | {"data_collection", "zdr"},
    "ollama": COMMON_KEYS | {"base_url", "allow_cloud"},
}


class ConfigError(ValueError):
    """models.toml (or an inline name) is wrong. The message says what and where."""


@dataclass(frozen=True)
class ModelProfile:
    name: str
    provider: Provider
    model: str
    effort: Effort | None = None
    max_tokens: int | None = None
    data_collection: DataCollection = "deny"
    zdr: bool = False
    base_url: str | None = None     # ollama only; None = OLLAMA_URL
    allow_cloud: bool = False       # ollama only

    @property
    def label(self) -> str:
        """What results tables should say: 'openrouter:meta-llama/llama-3.1-8b-instruct'."""
        return f"{self.provider}:{self.model}"


BUILTIN_DEFAULT = ModelProfile("opus", "anthropic", MODEL_ID, effort="low")


def find_config(start: Path | None = None) -> Path | None:
    """models.toml in `start` (default: the current folder) or the nearest parent."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / CONFIG_NAME
        if candidate.is_file():
            return candidate
    return None


def _profile(name: str, raw: dict[str, Any], where: str) -> ModelProfile:
    provider = raw.get("provider")
    if provider not in PROVIDERS:
        raise ConfigError(f"{where}: provider must be one of {', '.join(PROVIDERS)}, "
                          f"got {provider!r}")
    unknown = set(raw) - PROVIDER_KEYS[provider]
    if unknown:
        raise ConfigError(f"{where}: unknown or {provider}-incompatible keys: "
                          f"{', '.join(sorted(unknown))}")
    model = raw.get("model")
    if not isinstance(model, str) or not model:
        raise ConfigError(f"{where}: model must be a non-empty string")
    effort = raw.get("effort")
    if effort is not None and effort not in get_args(Effort):
        raise ConfigError(f"{where}: effort must be one of {', '.join(get_args(Effort))}")
    max_tokens = raw.get("max_tokens")
    if max_tokens is not None and (not isinstance(max_tokens, int) or max_tokens < 1):
        raise ConfigError(f"{where}: max_tokens must be a positive integer")
    data_collection = raw.get("data_collection", "deny")
    if data_collection not in get_args(DataCollection):
        raise ConfigError(f"{where}: data_collection must be 'deny' or 'allow'")
    zdr = raw.get("zdr", False)
    if not isinstance(zdr, bool):
        raise ConfigError(f"{where}: zdr must be true or false")
    base_url = raw.get("base_url")
    if base_url is not None and (not isinstance(base_url, str)
                                 or not base_url.startswith(("http://", "https://"))):
        raise ConfigError(f"{where}: base_url must be an http(s) URL")
    allow_cloud = raw.get("allow_cloud", False)
    if not isinstance(allow_cloud, bool):
        raise ConfigError(f"{where}: allow_cloud must be true or false")
    if provider == "ollama" and is_ollama_cloud(model) and not allow_cloud:
        raise ConfigError(f"{where}: {model!r} is an Ollama cloud model (prompts go to "
                          f"ollama.com); set allow_cloud = true to use it")
    return ModelProfile(name, cast(Provider, provider), model, cast(Effort | None, effort),
                        max_tokens, cast(DataCollection, data_collection), zdr,
                        base_url, allow_cloud)


def load_profiles(path: Path | None = None) -> tuple[str, dict[str, ModelProfile]]:
    """(default name, {name: profile}) from models.toml, or the built-in default."""
    path = path or find_config()
    if path is None:
        return BUILTIN_DEFAULT.name, {BUILTIN_DEFAULT.name: BUILTIN_DEFAULT}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{path}: not valid TOML: {error}") from error
    models = data.get("models", {})
    if not isinstance(models, dict) or not models:
        raise ConfigError(f"{path}: needs at least one [models.<name>] table")
    profiles = {name: _profile(name, raw, f"{path} [models.{name}]")
                for name, raw in models.items()}
    default = data.get("default", next(iter(profiles)))
    if default not in profiles:
        raise ConfigError(f"{path}: default = {default!r}, but there is no [models.{default}]")
    return default, profiles


def resolve(name: str | None = None, path: Path | None = None) -> ModelProfile:
    """A profile by name, the default for None, or an inline 'provider:model'."""
    default, profiles = load_profiles(path)
    if name is None:
        return profiles[default]
    if name in profiles:
        return profiles[name]
    provider, sep, model = name.partition(":")
    if sep and provider in PROVIDERS and model:
        return _profile(name, {"provider": provider, "model": model}, f"--model {name}")
    raise ConfigError(f"unknown model {name!r}. Known: {', '.join(sorted(profiles))}; "
                      f"or write it inline as provider:model "
                      f"(providers: {', '.join(PROVIDERS)})")


def build(profile: ModelProfile) -> Model:
    """The adapter for a profile. Raises MissingSecret if its key isn't set."""
    if profile.provider == "anthropic":
        if profile.max_tokens is None:
            return ClaudeModel(profile.model, profile.effort)
        return ClaudeModel(profile.model, profile.effort, profile.max_tokens)
    if profile.provider == "ollama":
        return OllamaModel(profile.model, profile.max_tokens or 4096,
                           base_url=profile.base_url or OLLAMA_URL,
                           allow_cloud=profile.allow_cloud)
    if profile.max_tokens is None:
        return OpenRouterModel(profile.model, data_collection=profile.data_collection,
                               zdr=profile.zdr)
    return OpenRouterModel(profile.model, profile.max_tokens,
                           data_collection=profile.data_collection, zdr=profile.zdr)


def make_model(name: str | None = None, path: Path | None = None) -> Model:
    """resolve() then build(): the one call the CLIs make."""
    return build(resolve(name, path))
