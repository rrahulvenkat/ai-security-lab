"""The one place that talks to a model.

The app only sees the `Model` protocol: give it a system prompt and a user
message, get a `Reply` back. Each provider gets an *adapter* that turns its
own API into that same shape, so swapping models never touches app code:

    ClaudeModel       Claude through the Anthropic SDK
    OpenRouterModel   any model on OpenRouter, through its OpenAI-compatible API

Which one runs is chosen by name from models.toml (see labkit.config).
Tests pass in fake models, so they run offline and cost nothing.
"""

import time
from dataclasses import dataclass
from typing import Literal, Protocol

import anthropic
import openai
from anthropic.types.beta import BetaMessageParam
from openai.types.chat import ChatCompletionMessageParam

from .secrets import require_secret

MODEL_ID = "claude-opus-5-5"
Effort = Literal["low", "medium", "high", "xhigh", "max"]
DataCollection = Literal["allow", "deny"]

OPENROUTER_URL = "https://openrouter.ai/api/v1"
OPENROUTER_KEY = "OPENROUTER_API_KEY"


@dataclass(frozen=True)
class Reply:
    text: str
    model: str                # which model actually answered (see fallbacks)
    stop_reason: str | None   # "refusal" is a result worth recording too
    provider: str | None = None   # "anthropic", "openrouter"; None for fakes
    input_tokens: int | None = None    # as the provider counted them; None if not reported
    output_tokens: int | None = None
    seconds: float | None = None       # wall-clock time of the API call


class Model(Protocol):
    def __call__(self, system: str, user: str) -> Reply: ...


class ClaudeModel:
    """Claude through the Anthropic SDK.

    Credentials: the SDK reads ANTHROPIC_API_KEY (labkit.load_env() puts
    the .env value there) or an `ant auth login` profile.

    Fallbacks: if Claude's safety classifiers decline a request, the API
    re-runs it on a fallback model. `Reply.model` records who answered,
    so a result is never credited to the wrong model.

    effort=None leaves the effort setting out of the request entirely.
    """

    def __init__(self, model: str = MODEL_ID, effort: Effort | None = "low",
                 max_tokens: int = 16000) -> None:
        self.client = anthropic.Anthropic()
        self.model = model
        self.effort = effort      # low: these tasks are easy, and runs stay cheap
        self.max_tokens = max_tokens

    def __call__(self, system: str, user: str) -> Reply:
        messages: list[BetaMessageParam] = [{"role": "user", "content": user}]
        start = time.perf_counter()
        if self.effort is None:
            response = self.client.beta.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=system,
                messages=messages, betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        else:
            response = self.client.beta.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=system,
                messages=messages, output_config={"effort": self.effort},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            )
        seconds = time.perf_counter() - start
        text = "".join(b.text for b in response.content if b.type == "text")
        return Reply(text=text, model=response.model, stop_reason=response.stop_reason,
                     provider="anthropic", input_tokens=response.usage.input_tokens,
                     output_tokens=response.usage.output_tokens, seconds=seconds)


class OpenRouterModel:
    """Any model on OpenRouter, through its OpenAI-compatible chat API.

    Credentials: OPENROUTER_API_KEY, read here and passed explicitly. (The
    openai SDK would otherwise fall back to OPENAI_API_KEY.)

    Privacy: OpenRouter forwards each request to a third-party provider.
    `data_collection="deny"` (the default) restricts it to providers that
    don't store or train on prompts; `zdr=True` to zero-data-retention
    endpoints only. Both are sent with every request, so they hold whatever
    the account settings say.

    No attribution headers are sent: on OpenRouter they create a public
    app page.

    Routing: OpenRouter may serve a request with a different model version
    than the one named. `Reply.model` is the one that actually answered.

    Stop reasons are OpenRouter's normalised finish_reason ("stop",
    "length", ...), except "content_filter", which becomes "refusal" so
    every adapter reports a refusal the same way.
    """

    def __init__(self, model: str, max_tokens: int = 4096,
                 data_collection: DataCollection = "deny", zdr: bool = False,
                 client: openai.OpenAI | None = None) -> None:
        self.client = client or openai.OpenAI(base_url=OPENROUTER_URL,
                                              api_key=require_secret(OPENROUTER_KEY))
        self.model = model
        self.max_tokens = max_tokens
        self.provider_prefs: dict[str, object] = {"data_collection": data_collection}
        if zdr:
            self.provider_prefs["zdr"] = True

    def __call__(self, system: str, user: str) -> Reply:
        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        start = time.perf_counter()
        response = self.client.chat.completions.create(
            model=self.model, messages=messages, max_tokens=self.max_tokens,
            extra_body={"provider": self.provider_prefs},
        )
        seconds = time.perf_counter() - start
        usage = response.usage
        tokens_in = usage.prompt_tokens if usage else None
        tokens_out = usage.completion_tokens if usage else None
        if not response.choices:
            return Reply(text="", model=response.model or self.model, stop_reason="error",
                         provider="openrouter", input_tokens=tokens_in,
                         output_tokens=tokens_out, seconds=seconds)
        choice = response.choices[0]
        stop = "refusal" if choice.finish_reason == "content_filter" else choice.finish_reason
        return Reply(text=choice.message.content or "", model=response.model or self.model,
                     stop_reason=stop, provider="openrouter", input_tokens=tokens_in,
                     output_tokens=tokens_out, seconds=seconds)
