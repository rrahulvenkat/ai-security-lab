"""The one place that talks to a model.

The app only sees the `Model` protocol: give it a system prompt and a user
message, get a `Reply` back. Tests pass in fake models, so they run offline
and cost nothing; `ClaudeModel` is the real one.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

import anthropic
from anthropic.types.beta import BetaMessageParam

MODEL_ID = "claude-opus-5-5"
Effort = Literal["low", "medium", "high", "xhigh", "max"]


@dataclass(frozen=True)
class Reply:
    text: str
    model: str                # which model actually answered (see fallbacks)
    stop_reason: str | None   # "refusal" is a result worth recording too


class Model(Protocol):
    def __call__(self, system: str, user: str) -> Reply: ...


class ClaudeModel:
    """Claude through the Anthropic SDK.

    Credentials: the SDK reads ANTHROPIC_API_KEY (labkit.load_env() puts
    the .env value there) or an `ant auth login` profile.

    Fallbacks: if Claude's safety classifiers decline a request, the API
    re-runs it on a fallback model. `Reply.model` records who answered,
    so a result is never credited to the wrong model.
    """

    def __init__(self, model: str = MODEL_ID, effort: Effort = "low") -> None:
        self.client = anthropic.Anthropic()
        self.model = model
        self.effort = effort      # low: summaries are easy, and runs stay cheap

    def __call__(self, system: str, user: str) -> Reply:
        messages: list[BetaMessageParam] = [{"role": "user", "content": user}]
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            messages=messages,
            output_config={"effort": self.effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        text = "".join(b.text for b in response.content if b.type == "text")
        return Reply(text=text, model=response.model, stop_reason=response.stop_reason)
