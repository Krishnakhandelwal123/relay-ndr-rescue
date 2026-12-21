"""No free text, tools, identifiers, generated replies or authority across this boundary."""

import asyncio
import time
from typing import Literal, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from relay.config import Settings

type Language = Literal["en", "hinglish", "hi", "ta"]
type Slot = Literal["morning", "afternoon", "evening"]
type Intent = Literal[
    "reattempt",
    "address_update",
    "prepaid",
    "rto",
    "denial",
    "reject_slot",
    "affirm",
    "negative",
    "correction",
    "opt_out",
    "human",
    "redirect",
    "abuse",
    "no_promise",
    "unclear",
    "payment_question",
]
type Missing = Literal["date", "slot", "line1", "city", "landmark", "pincode"]
type Cue = Literal[
    "availability",
    "reschedule",
    "day",
    "slot",
    "payment",
    "link",
    "cash",
    "address",
    "landmark",
    "reject",
    "correction",
    "return",
    "order",
    "question",
    "human",
    "other",
    "negative",
    "affirmative",
    "alternative",
    "delivery",
    "unavailable",
    "prefer",
]


class SafeInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    language: Language
    cues: tuple[Cue, ...]
    missing: tuple[Missing, ...]
    pending: Literal["reattempt", "address", "rto", "payment-mode", "none"]


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    language: Language
    intent: Intent
    secondary: Intent | None
    ambiguous: bool
    slot: Slot | None
    missing: list[Missing]


class Usage(BaseModel):
    status: str = "local"
    input_tokens: int = 0
    output_tokens: int = 0
    ms: int = 0


class Result(BaseModel):
    proposal: Interpretation | None = None
    usage: Usage = Field(default_factory=Usage)


class Provider(Protocol):
    async def interpret(self, turn: SafeInput) -> Result: ...


class Local:
    async def interpret(self, turn: SafeInput) -> Result:
        return Result()


class OpenAI:
    def __init__(
        self, key: SecretStr, model: str, transport: httpx.AsyncBaseTransport | None = None
    ):
        self.key = key
        self.model = model
        self.transport = transport

    async def interpret(self, turn: SafeInput) -> Result:
        started = time.monotonic()
        result = Result(usage=Usage(status="unavailable"))
        payload = {
            "model": self.model,
            "store": False,
            "max_completion_tokens": 320,
            "messages": [
                {
                    "role": "system",
                    "content": "Classify delivery intent using only ordered semantic cues. A payment inquiry is not consent. Indicate ambiguity if contradictory. Never invent slots or facts.",
                },
                {"role": "user", "content": turn.model_dump_json()},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "delivery_intent",
                    "strict": True,
                    "schema": Interpretation.model_json_schema(),
                },
            },
        }
        try:
            async with (
                asyncio.timeout(6),
                httpx.AsyncClient(
                    timeout=2.7, trust_env=False, transport=self.transport
                ) as client,
            ):
                for attempt in range(2):
                    try:
                        response = await client.post(
                            "https://api.openai.com/v1/chat/completions",
                            json=payload,
                            headers={"Authorization": "Bearer " + self.key.get_secret_value()},
                        )
                        if attempt == 0 and response.status_code >= 500:
                            await asyncio.sleep(0.15)
                            continue
                        if response.status_code != 200:
                            break
                        result.usage.status = "invalid"
                        data = response.json()
                        usage = data.get("usage") or {}
                        for field, target in [
                            ("prompt_tokens", "input_tokens"),
                            ("completion_tokens", "output_tokens"),
                        ]:
                            count = usage.get(field)
                            if type(count) is int and 0 <= count < 10000000:
                                setattr(result.usage, target, count)
                        choice = data["choices"][0]
                        if choice["finish_reason"] != "stop" or choice["message"].get(
                            "refusal"
                        ):
                            result.usage.status = "incomplete_or_refused"
                            break
                        result.proposal = Interpretation.model_validate_json(
                            choice["message"]["content"]
                        )
                        result.usage.status = "ok"
                        break
                    except httpx.TransportError:
                        if attempt == 0:
                            await asyncio.sleep(0.15)
        except (
            TimeoutError,
            ValueError,
            TypeError,
            IndexError,
            KeyError,
            AttributeError,
            httpx.HTTPError,
        ):
            pass
        result.usage.ms = round((time.monotonic() - started) * 1000)
        return result


def provider(settings: Settings) -> Provider:
    if settings.ai_provider == "openai" and settings.openai_api_key:
        return OpenAI(settings.openai_api_key, settings.ai_model)
    return Local()
