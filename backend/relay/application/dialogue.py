"""One deterministic turn. A proposal cannot mutate a shipment."""

from datetime import datetime
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from relay.integrations.tms import TMS, Fault
from relay.intelligence.extract import Details, clean, extract
from relay.intelligence.phrases import LANGUAGES, say
from relay.intelligence.provider import Language, Missing, Provider, SafeInput, Usage
from relay.policy.transport import IST, ROUTES, Address, Change, Prepaid, Reattempt, Return

type Action = Literal["reattempt", "address", "payment-mode", "rto"]


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    tone: Literal["neutral", "warm"] = "neutral"
    languages: tuple[Language, ...] = Field(default=LANGUAGES, min_length=1)
    actions: tuple[Action, ...] = ("reattempt", "address", "payment-mode", "rto")
    remind_minutes: int = Field(default=30, ge=1, le=1440)
    escalate_minutes: int = Field(default=60, ge=1, le=1440)


class Memory(BaseModel):
    language: Language
    reason: str
    rules: Rules
    draft: Details = Details()
    missing: list[Missing] = []
    address_mode: bool = False
    denials: int = 0
    unclear: int = 0
    proposal: Action | None = None
    previous_denial: str = ""
    address_source: dict[str, str] | None = None

    def render(self, key: str, *args: str) -> str:
        return say(self.language, key, *args)


class Plan(BaseModel):
    reply: str
    key: str
    change: Change | None = None
    consent: bool = False
    usage: Usage = Usage()


async def decide(
    m: Memory, text: str, now: datetime, client: TMS, awb: str, model: Provider
) -> Plan:
    today = now.astimezone(IST).date()
    f = extract(text, m.language, today, m.missing, m.address_mode)
    usage = Usage()

    def ask(key: str, *args: str) -> Plan:
        return Plan(reply=m.render(key, *args), key=key, usage=usage)

    def clarify() -> Plan:
        m.unclear += 1
        return ask("human" if m.unclear >= 2 else "clarify")

    intent = f.intent
    if f.language in m.rules.languages:
        m.language = f.language
    if intent == "abuse":
        return ask("close_politely")
    if f.language not in m.rules.languages:
        return ask("human")
    if intent in ("no_promise", "redirect", "human", "opt_out"):
        return ask(intent)
    if f.ambiguous:
        m.draft = Details()
        m.missing = []
        m.denials = 0
        return clarify()
    if intent == "affirm":
        if m.proposal is not None:
            return Plan(reply="", key="confirm", consent=True)
        if m.reason == "CUSTOMER_REFUSED":
            return ask("date")
        return clarify()
    if intent in ("negative", "reject_slot"):
        m.draft = Details()
        m.denials = 0
        return ask(
            "date" if m.proposal == "reattempt" or intent == "reject_slot" else "clarify"
        )
    if f.cues and intent == "unclear":
        hint = await model.interpret(
            SafeInput(
                language=m.language,
                cues=tuple(f.cues),
                missing=tuple(m.missing),
                pending=m.proposal or "none",
            )
        )
        usage = hint.usage
        guess = hint.proposal
        if (
            guess
            and guess.language == f.language
            and not guess.ambiguous
            and not guess.secondary
            and guess.slot in (None, f.details.slot)
        ):
            # Use grounded routing suggestions only. Consent, dates and writes are local.
            if intent == "unclear":
                if guess.intent == "reattempt" and set(f.cues) & {
                    "reschedule",
                    "availability",
                    "delivery",
                }:
                    intent = "reattempt"
                elif guess.intent in ("payment_question", "prepaid") and "payment" in f.cues:
                    intent = "payment_question"
                elif guess.intent in ("human", "redirect"):
                    return ask(guess.intent)
    if intent in ("unclear", "correction"):
        return clarify()
    m.unclear = 0
    change: Change
    d = f.details
    if intent in ("denial", "rto"):
        if (
            intent == "denial"
            and m.proposal == "rto"
            and m.denials
            and m.previous_denial != clean(text)
            and "?" not in text
            and not f.correction
        ):
            return Plan(reply="", key="confirm", consent=True)
        m.denials = int(intent == "denial")
        m.previous_denial = clean(text)
        change = Return(reason="Customer confirmed return")
    elif intent in ("prepaid", "payment_question"):
        change = Prepaid(mode="prepaid")
    elif intent == "reattempt":
        m.address_mode = False
        if m.proposal not in (None, "reattempt"):
            m.draft = Details()
        if d.slot:
            m.draft.slot = d.slot
        if d.date_value or f.invalid_date:
            m.draft.date_value = None if f.invalid_date else d.date_value
        when, slot = m.draft.date_value, m.draft.slot
        if when and (when < today or when.weekday() == 6):
            m.draft.date_value = when = None
        m.missing = []
        if not when:
            m.missing.append("date")
        if not slot:
            m.missing.append("slot")
        if not when or not slot:
            return ask(m.missing[0])
        change = Reattempt(date=when, slot=slot, note="Confirmed delivery window")
    elif intent == "address_update":
        m.address_mode = True
        for field in ("line1", "landmark", "city", "pincode"):
            if value := getattr(d, field):
                setattr(m.draft, field, value)
        a = m.draft
        if f.bad_pin:
            a.pincode = ""
        if not a.city or (d.landmark and not a.line1):
            try:
                original = (await client.shipment(awb)).address
            except Fault:
                return ask("human")
            if m.address_source is not None and m.address_source != original:
                return ask("human")
            m.address_source = original
            a.city = a.city or original.get("city", "")
            if d.landmark and not a.line1 and not f.bad_pin:
                a.line1 = original.get("line1", "")
                a.pincode = a.pincode or original.get("pincode", "")
        m.missing = [key for key in ADDRESS_KEYS if not getattr(a, key)]
        if f.bad_pin:
            return ask("pincode")
        if m.missing:
            return ask(m.missing[0])
        try:
            change = Address(line1=a.line1, city=a.city, landmark=a.landmark, pincode=a.pincode)
            if not await client.serviceable(change.pincode):
                a.pincode = ""
                m.missing = ["pincode"]
                return ask("pincode")
        except ValidationError:
            return clarify()
        except Fault:
            return ask("human")
    else:
        return clarify()
    kind = cast(Action, ROUTES[type(change)])
    if kind not in m.rules.actions:
        return ask("human")
    m.missing = []
    values: tuple[str, ...] = ()
    if isinstance(change, Address):
        values = (", ".join([change.line1, change.landmark, change.city, change.pincode]),)
    if isinstance(change, Reattempt):
        values = (change.date.isoformat(), m.render(change.slot))
    result = ask(kind, *values)
    result.change = change
    return result


ADDRESS_KEYS: tuple[Missing, ...] = ("line1", "landmark", "city", "pincode")
