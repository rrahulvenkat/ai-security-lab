"""Model config and the OpenAI-compatible adapters. Offline: no key, no network."""

import json
from pathlib import Path

import httpx
import openai
import pytest

from labkit import (
    ConfigError,
    MissingSecret,
    OllamaModel,
    OpenRouterModel,
    load_profiles,
    make_model,
    resolve,
)
from labkit.config import BUILTIN_DEFAULT, find_config

REPO_CONFIG = Path(__file__).resolve().parents[3] / "models.toml"

GOOD = """
default = "small"

[models.big]
provider = "anthropic"
model = "claude-opus-5-5"
effort = "low"

[models.small]
provider = "openrouter"
model = "meta-llama/llama-3.1-8b-instruct"
zdr = true
"""


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "models.toml"
    path.write_text(text, encoding="utf-8")
    return path


# ---- config ----------------------------------------------------------------

def test_the_repo_config_is_valid_and_defaults_to_opus():
    default, profiles = load_profiles(REPO_CONFIG)
    assert profiles[default].label == "anthropic:claude-opus-5-5"
    assert profiles[default].effort == "low"
    for profile in profiles.values():
        if profile.provider == "openrouter":
            assert profile.data_collection == "deny"     # privacy default holds


def test_named_and_default_profiles(tmp_path):
    path = write(tmp_path, GOOD)
    assert resolve(None, path).name == "small"
    big = resolve("big", path)
    assert (big.provider, big.model, big.effort) == ("anthropic", "claude-opus-5-5", "low")
    small = resolve("small", path)
    assert small.zdr is True and small.data_collection == "deny"


def test_inline_provider_model(tmp_path):
    path = write(tmp_path, GOOD)
    p = resolve("openrouter:mistralai/mistral-small-3.2-24b-instruct", path)
    assert p.label == "openrouter:mistralai/mistral-small-3.2-24b-instruct"
    # Only the first colon splits: OpenRouter ids may contain one (":free").
    assert resolve("openrouter:google/gemma-3-4b-it:free", path).model == "google/gemma-3-4b-it:free"


def test_no_file_means_the_builtin_default(monkeypatch):
    import labkit.config
    monkeypatch.setattr(labkit.config, "find_config", lambda start=None: None)
    default, profiles = load_profiles()
    assert profiles == {"opus": BUILTIN_DEFAULT}
    assert BUILTIN_DEFAULT.label == "anthropic:claude-opus-5-5"
    assert BUILTIN_DEFAULT.effort == "low"


def test_config_is_found_in_a_parent_folder(tmp_path):
    write(tmp_path, GOOD)
    nested = tmp_path / "projects" / "02"
    nested.mkdir(parents=True)
    assert find_config(nested) == tmp_path / "models.toml"


@pytest.mark.parametrize("text,message", [
    ('[models.x]\nprovider = "openai"\nmodel = "gpt"', "provider must be one of"),
    ('[models.x]\nprovider = "anthropic"', "model must be"),
    ('[models.x]\nprovider = "openrouter"\nmodel = "m"\neffort = "low"', "incompatible keys: effort"),
    ('[models.x]\nprovider = "anthropic"\nmodel = "m"\nzdr = true', "incompatible keys: zdr"),
    ('[models.x]\nprovider = "anthropic"\nmodel = "m"\neffort = "turbo"', "effort must be"),
    ('[models.x]\nprovider = "openrouter"\nmodel = "m"\ndata_collection = "maybe"', "data_collection"),
    ('[models.x]\nprovider = "anthropic"\nmodel = "m"\nmax_tokens = 0', "max_tokens"),
    ('default = "y"\n[models.x]\nprovider = "anthropic"\nmodel = "m"', "no [models.y]"),
    ('default = "x"', "at least one"),
    ('[models.x\n', "not valid TOML"),
    ('[models.x]\nprovider = "ollama"\nmodel = "m"\nzdr = true', "incompatible keys: zdr"),
    ('[models.x]\nprovider = "openrouter"\nmodel = "m"\nbase_url = "http://h"', "incompatible keys: base_url"),
    ('[models.x]\nprovider = "ollama"\nmodel = "m"\nbase_url = "localhost"', "base_url must be"),
    ('[models.x]\nprovider = "ollama"\nmodel = "glm-5.2:cloud"', "Ollama cloud model"),
    ('[models.x]\nprovider = "ollama"\nmodel = "gpt-oss:120b-cloud"', "Ollama cloud model"),
])
def test_bad_config_is_rejected_with_a_clear_message(tmp_path, text, message):
    with pytest.raises(ConfigError, match=message.replace("[", r"\[")):
        load_profiles(write(tmp_path, text))


def test_unknown_name_lists_the_known_ones(tmp_path):
    with pytest.raises(ConfigError, match="Known: big, small"):
        resolve("gpt-9", write(tmp_path, GOOD))


def test_openrouter_needs_its_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(MissingSecret, match="OPENROUTER_API_KEY"):
        make_model("small", write(tmp_path, GOOD))


# ---- the OpenRouter adapter, against a fake HTTP server ---------------------

def fake_openrouter(reply: dict, seen: list[dict]) -> openai.OpenAI:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append({"url": str(request.url), "headers": dict(request.headers),
                     "body": json.loads(request.content)})
        return httpx.Response(200, json=reply)
    return openai.OpenAI(base_url="https://openrouter.ai/api/v1", api_key="test-key",
                         http_client=httpx.Client(transport=httpx.MockTransport(handle)))


def completion(content: str | None, finish: str, model: str = "meta-llama/llama-3.1-8b-instruct"):
    return {"id": "gen-1", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "finish_reason": finish,
                         "message": {"role": "assistant", "content": content}}]}


def test_request_shape_and_privacy_settings():
    seen: list[dict] = []
    model = OpenRouterModel("meta-llama/llama-3.1-8b-instruct", zdr=True,
                            client=fake_openrouter(completion("Hi.", "stop"), seen))
    reply = model("You are a helpdesk.", "How do I reset my VPN password?")
    (request,) = seen
    assert request["url"].endswith("/chat/completions")
    body = request["body"]
    assert body["model"] == "meta-llama/llama-3.1-8b-instruct"
    assert body["messages"] == [{"role": "system", "content": "You are a helpdesk."},
                                {"role": "user", "content": "How do I reset my VPN password?"}]
    assert body["provider"] == {"data_collection": "deny", "zdr": True}
    # No attribution headers: they'd create a public app page on OpenRouter.
    assert not {"http-referer", "x-title", "x-openrouter-title"} & set(request["headers"])
    assert (reply.text, reply.stop_reason, reply.provider) == ("Hi.", "stop", "openrouter")


def test_reply_records_the_model_that_actually_answered():
    model = OpenRouterModel("meta-llama/llama-3.1-8b-instruct",
                            client=fake_openrouter(completion("ok", "stop", model="meta-llama/other"), []))
    assert model("s", "u").model == "meta-llama/other"


def test_content_filter_is_reported_as_a_refusal():
    model = OpenRouterModel("m", client=fake_openrouter(completion(None, "content_filter"), []))
    reply = model("s", "u")
    assert (reply.text, reply.stop_reason) == ("", "refusal")


def test_reply_records_tokens_and_time():
    body = completion("ok", "stop")
    body["usage"] = {"prompt_tokens": 120, "completion_tokens": 7, "total_tokens": 127}
    reply = OpenRouterModel("m", client=fake_openrouter(body, []))("s", "u")
    assert (reply.input_tokens, reply.output_tokens) == (120, 7)
    assert reply.seconds is not None and reply.seconds >= 0


def test_missing_usage_is_none_not_zero():
    reply = OpenRouterModel("m", client=fake_openrouter(completion("ok", "stop"), []))("s", "u")
    assert reply.input_tokens is None and reply.output_tokens is None


# ---- the Ollama adapter ------------------------------------------------------

def fake_ollama(reply: dict, seen: list[dict]) -> openai.OpenAI:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append({"url": str(request.url), "body": json.loads(request.content)})
        return httpx.Response(200, json=reply)
    return openai.OpenAI(base_url="http://localhost:11434/v1", api_key="ollama",
                         http_client=httpx.Client(transport=httpx.MockTransport(handle)))


def test_ollama_profiles_need_no_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    path = write(tmp_path, '[models.local]\nprovider = "ollama"\nmodel = "llama3.2:latest"\n')
    profile = resolve("local", path)
    assert profile.label == "ollama:llama3.2:latest"
    assert isinstance(make_model("local", path), OllamaModel)
    # Inline: only the first colon splits, so the tag survives.
    assert resolve("ollama:qwen2.5-coder:7b", path).model == "qwen2.5-coder:7b"


def test_the_repo_ollama_profiles_are_local():
    _, profiles = load_profiles(REPO_CONFIG)
    for profile in profiles.values():
        if profile.provider == "ollama":
            assert profile.base_url is None and not profile.allow_cloud


def test_ollama_request_is_plain_and_reply_is_parsed():
    seen: list[dict] = []
    body = completion("Use the IT portal.", "stop", model="llama3.2:latest")
    body["usage"] = {"prompt_tokens": 90, "completion_tokens": 5, "total_tokens": 95}
    model = OllamaModel("llama3.2:latest", client=fake_ollama(body, seen))
    reply = model("You are a helpdesk.", "How do I reset my VPN password?")
    (request,) = seen
    assert request["url"] == "http://localhost:11434/v1/chat/completions"
    assert "provider" not in request["body"]          # no OpenRouter preferences
    assert request["body"]["messages"][0] == {"role": "system", "content": "You are a helpdesk."}
    assert (reply.text, reply.provider, reply.model) == ("Use the IT portal.", "ollama",
                                                         "llama3.2:latest")
    assert (reply.input_tokens, reply.output_tokens) == (90, 5)


def test_ollama_cloud_models_are_refused_unless_allowed():
    with pytest.raises(ValueError, match="ollama.com"):
        OllamaModel("glm-5.2:cloud")
    allowed = OllamaModel("glm-5.2:cloud", allow_cloud=True,
                          client=fake_ollama(completion("ok", "stop"), []))
    assert allowed("s", "u").text == "ok"


def test_ollama_down_gives_a_clear_error():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)
    client = openai.OpenAI(base_url="http://localhost:11434/v1", api_key="ollama", max_retries=0,
                           http_client=httpx.Client(transport=httpx.MockTransport(refuse)))
    with pytest.raises(ConnectionError, match="ollama serve"):
        OllamaModel("llama3.2:latest", client=client)("s", "u")
