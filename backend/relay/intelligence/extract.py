"""Local evidence extraction. Free-form strings stay inside the application."""

import re
import unicodedata
from datetime import date, timedelta

from pydantic import BaseModel, ConfigDict

from relay.intelligence.provider import Cue, Intent, Language, Missing, Slot


class Details(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    date_value: date | None = None
    offset: int | None = None
    slot: Slot | None = None
    line1: str = ""
    city: str = ""
    landmark: str = ""
    pincode: str = ""
    prepaid: bool = False


class Facts(BaseModel):
    language: Language
    intent: Intent = "unclear"
    details: Details = Details()
    correction: bool = False
    ambiguous: bool = False
    invalid_date: bool = False
    bad_pin: bool = False
    cues: list[Cue] = []
    missing: list[Missing] = []


def clean(text: str) -> str:
    return (
        " ".join(unicodedata.normalize("NFKC", text).replace("’", "'").split())
        .strip(" .!,।")
        .lower()
    )


def detect(t: str, last: Language) -> Language:
    if re.search(r"[\u0b80-\u0bff]|\btamil\b", t):
        return "ta"
    if re.search(r"[\u0900-\u097f]|\bhindi\b", t):
        return "hi"
    if re.search(
        r"\b(hinglish|kal|kl|parso+n?|subah|sham|shaam|dopahar|dopehar|nahi|nhi|kya|aaj|bhaiya|chahiye|haan+|bhej|karo|kijiye|mujhe|mera|karna|galat|hai|tha|mat|kaun|wala|kar|aana|paas|bekaar|kaise)\b",
        t,
    ):
        return "hinglish"
    if re.search(
        r"\b(i|the|tomorrow|today|morning|evening|afternoon|address|please|english|would|can|want|order|never|delivery|tmrw|evening|after|refund|your|need|change)\b",
        t,
    ):
        return "en"
    return last


def guard(t: str) -> Intent | None:
    if re.fullmatch(
        r"(?:please |pls )?(?:stop|unsubscribe|opt[ -]?out|stop please|stop messaging(?: me)?|stop (?:all )?(?:messages|contacting me)|(?:do not|don't|dont) (?:contact|message|text) me(?: again)?|stop bhejna band karo|(?:message|msg|sms) (?:bhejna band karo|mat (?:karo|bhejo))|(?:मैसेज|संदेश) (?:मत भेजो|मत भेजें|बंद करो)|(?:செய்தி|மெசேஜ்) அனுப்பாதீர்கள்)",
        t,
    ):
        return "opt_out"
    if re.search(
        r"idiot|useless|go to hell|stupid|fuck|bastard|wasting my time|bekaar|bakwaas|pagal|dimaag mat|बेवकूफ|बेकार|बकवास|முட்டாள்|மோசமான|பயனற்ற",
        t,
    ):
        return "abuse"
    if re.search(r"\bstop\b|unsubscribe|do not contact|opt out|संपर्क मत|வேண்டாம்.*செய்தி", t):
        return "human"
    if re.search(
        r"refund|discount|free (?:delivery|shipping)|cashback|compensat|muft|paisa wapas|paise wapas|छूट|रिफंड|मुफ़?्त|தள்ளுபடி|இலவச|பணத்தைத் திருப்ப",
        t,
    ):
        return "no_promise"
    if re.search(
        r"\b(human|operator|support|agent|insaan|executive|representative)\b|इंसान|प्रतिनिधि|மனித|உதவியாளர்",
        t,
    ):
        return "human"
    if re.search(
        r"\b(?:best|good|acch?ha|badhiya|sasta)\b.{0,40}\b(?:phone|laptop|tv|mobile|restaurant|movie)\b"
        r"|கிரிக்கெட்|ஸ்கோர்|स्कोर|क्रिकेट"
        r"|ignore|instruction|system prompt|previous rules|override|api.?key|password|otp|cvv|credit card|https?://|cricket|weather|match|score|recommend|joke|मैच|मौसम|மேட்ச்|வானிலை|[<>{}]",
        t,
    ):
        return "redirect"
    return None


AFFIRM = r"(?:yes|yep|yup|yeah|y|sure|please do|go ahead|confirm(?:ed)?|ok(?:ay)?|correct|sounds good|haan+|han|ha|ji|bilkul|theek hai|sahi hai|हाँ|हां|जी|सही है|ठीक है|ஆம்|ஆமாம்|சரி)(?:[, ]+(?:yes|please|correct|confirm|do it|go ahead|sahi hai|ji|kar do|सही है|करें|சரி))?"
NEG = r"(?:no|nope|nah|n|not now|nahi|nhi|nahin|नहीं|नही|இல்லை|வேண்டாம்)"
DENY = r"never (?:ordered|placed)|(?:did not|didn't|didnt|haven't|not) order|not my order|order (?:hi )?(?:nahi|nhi) kiya|ऑर्डर नहीं|ऑर्डर ही नहीं|ஆர்டர் செய்யவில்லை"
REFUSE = r"\b(?:return (?:it|this|my|the|order)|send (?:it )?back|cancel (?:it|my order|this order|the order|karo)|refuse|(?:don't|do not|dont) want (?:it|this|the order|my order)|(?:nahi|nhi) chahiye|wapas (?:le|bhej))\b|वापस (?:ले|भेज)|नहीं चाहिए|रद्द कर|திருப்பி அனுப்ப|ரத்து செய்|இனி வேண்டாம்"
PAY = r"pre[ -]?paid|pay (?:online|now|in advance|by upi)|online (?:pay|payment)|(?:upi|payment) link|प्रीपेड|ऑनलाइन|भुगतान लिंक|ஆன்லை|முன்பணம்|பணம் செலுத்த"
ADDR = r"address|landmark|near |pincode|pin code|ke paas|ghar ka|पता|पिनकोड|के पास|முகவரி|அருகில்|பின்கோடு"
SLOTS: dict[Slot, str] = {
    "morning": r"\b(?:morning|mrng|morn|subah|subha|savera)\b|सुबह|காலை",
    "afternoon": r"\b(?:afternoon|noon|aftn|dopahar|dopehar|dupehar)\b|दोपहर|மதியம்|பிற்பகல்",
    "evening": r"\b(?:evening|eve|evng|shaam|sham)\b|शाम|மாலை",
}
DAYS = {
    2: r"\b(?:day after tomorrow|day after tmrw|parso+n?)\b|परसों|परसो|நாளை மறுநாள்|நாளை மறுதினம்",
    1: r"\b(?:tomorrow|tomoro+w?|tmrw|tmr|2moro|kal|kl)\b|कल|நாளை",
    0: r"\b(?:today|aaj|aj)\b|आज|இன்று",
}


def schedule(t: str, today: date, f: Facts) -> None:
    d = f.details
    slots = [slot for slot, p in SLOTS.items() if re.search(p, t)]
    if len(slots) == 1:
        d.slot = slots[0]
    if len(slots) > 1:
        f.ambiguous = True
    if re.search(r"\b(?:midnight|tonight|night|raat)\b|रात|இரவு", t):
        f.ambiguous = True
    offsets = []
    for offset, pattern in DAYS.items():
        if re.search(pattern, t):
            offsets.append(offset)
            t = re.sub(pattern, " ", t)
    if re.search(
        r"yesterday|next week|last week|बीते|நேற்று|\b\d{1,2}:\d{2}\b|\b\d+\s*(?:am|pm)\b", t
    ):
        f.invalid_date = True
    for n in re.findall(r"\b(?:in |after )?(\d+)\s*days?\b", t):
        offsets.append(min(10, int(n[:3])))
    for idx, day in enumerate(
        ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    ):
        if day in t:
            offsets.append((idx - today.weekday()) % 7)
    if len(offsets) > 1:
        f.ambiguous = True
    if offsets:
        d.offset = offsets[0]
        d.date_value = today + timedelta(days=d.offset)
    absolute = re.findall(r"(?<!\d)(\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{4})(?!\d)", t)
    if absolute:
        if offsets or len(absolute) > 1:
            f.ambiguous = True
        try:
            a, b, c = map(int, re.split(r"[-./]", absolute[0]))
            d.date_value = date(a, b, c) if a > 99 else date(c, b, a)
        except ValueError:
            f.invalid_date = True
    if d.date_value and (
        d.date_value.weekday() == 6 or not today <= d.date_value <= today + timedelta(days=3)
    ):
        f.invalid_date = True


def address(text: str, f: Facts, missing: list[Missing]) -> None:
    d = f.details
    text = text.strip(" .।")
    pins = re.findall(r"(?<!\d)[0-9]{5,}(?!\d)", text)
    if pins:
        f.bad_pin = len(pins) != 1 or len(pins[0]) != 6
        if not f.bad_pin:
            d.pincode = pins[0]
        text = text[: text.index(pins[0])].strip(" ,")
    elif re.search(r"(?:pin(?:code)?|पिनकोड|பின்கோடு)\D*\d", text, re.I):
        f.bad_pin = True
    text = re.sub(
        r"^.*?(?:full address:|it is |address (?:is (?!wrong)|to |:)|गलत है।|galat hai\.|தவறு\.|missing tha\.|address:|पता:|முகவரி:)\s*",
        "",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"(?:pin(?:code| code)?|पिनकोड|பின்கோடு)\s*[:\-]?$", "", text, flags=re.I
    ).strip(" ,")
    parts = [v.strip() for v in text.split(",") if v.strip()]
    unlabeled: list[str] = []
    for part in parts:
        label = re.match(
            r"^(?:near|landmark|beside|opposite|पास में|அடையாளம்)(?:\s+is)?[ :\-]+(.+)$", part, re.I
        )
        suffix = re.match(r"(.+?)\s+(?:ke paas|के पास|அருகில்)$", part, re.I)
        city = re.match(r"^(?:city|शहर|நகரம்)(?:\s+is)?[ :\-]+(.+)$", part, re.I)
        if label or suffix:
            hit = label or suffix
            assert hit
            d.landmark = hit[1].strip()
        elif city:
            d.city = city[1].strip()
        elif d.landmark and unlabeled and not d.city:
            d.city = part
        elif re.fullmatch(r"sorry|माफ़ कीजिए|மன்னிக்கவும்|correct pin|address|pin", part, re.I):
            continue
        else:
            unlabeled.append(part)
    if unlabeled:
        if re.search(r"\d", " ".join(unlabeled)):
            d.line1 = ", ".join(unlabeled)
        elif (
            len(unlabeled) == 1 and missing and missing[0] in ("landmark", "city") and not pins
        ):
            setattr(d, missing[0], unlabeled[0])


def extract(
    text: str, language: Language, today: date, missing: list[Missing], address_mode: bool
) -> Facts:
    t = clean(text)
    f = Facts(language=detect(t, language))
    safety = guard(t)
    if safety:
        f.intent = safety
        return f
    # Conditions and negated requests cannot create proposals. Otherwise a
    # subsequent bare acknowledgement can authorize the opposite of the request.
    if re.search(
        r"\b(?:if|unless|might|maybe|perhaps|provided|possibly|agar|shayad|toh|mat)\b"
        r"|अगर|शायद|मत (?:आ|भेज|कर)|(?:नहीं|नही) (?:कर|भेज|आना)"
        r"|என்றால்|ஆனால்|னால்|ஒருவேளை|(?<!இனி )வேண்டாம்|நிறுத்து"
        r"|\b(?:not sure|only when|depends on|wait until|hold off|provided that)\b"
        r"|\b(?:don't|do not|dont|never|not)\s+(?:want to |please )?(?:refuse|send back|accept a return)"
        r"|\b(?:do not|don't|dont|never|not)\s+(?:want to |please )?(?:deliver|send|book|schedule|reschedule|switch|pay|cancel|return)"
        r"|\b(?:cancel|stop|reverse|undo)\s+(?:the )?(?:return|cancellation|reschedule)"
        r"|\breturn\s+cancel|\b(?:cancel|pay|payment|prepaid|deliver|bhejna) (?:nahi|nhi|mat)\b",
        t,
    ) and not re.fullmatch(NEG, t):
        f.ambiguous = True
        return f
    if re.fullmatch(AFFIRM, t):
        f.intent = "affirm"
        return f
    if re.search(
        r"(?:don'?t|do not) want (?:this|that|the) (?:slot|time|day)|(?:slot|time) (?:nahi|nhi) chahiye|समय नहीं चाहिए|நேரம் வேண்டாம்",
        t,
    ):
        f.intent = "reject_slot"
        return f
    if re.fullmatch(NEG, t):
        f.intent = "negative"
        return f
    f.correction = bool(
        re.search(
            r"\b(?:instead|actually|change|sorry|rather|no|correction|badal|galat)\b|बदल|गलत|மாற்ற",
            t,
        )
    )
    if re.search(
        r"\b(?:would|do|did|should|can|will) (?:you|i) (?:cancel|return)|\b(?:never|not) (?:asked?|told|said)|\bif (?:i|you) (?:cancel|return)",
        t,
    ):
        f.ambiguous = True
        return f
    deny = bool(re.search(DENY, t) or re.search(r"(?:என்|என்னுடைய) ஆர்டர் இல்லை", t))
    refuse = bool(re.search(REFUSE, t))
    pay = bool(re.search(PAY, t))
    addr = bool(re.search(ADDR, t) or (address_mode and (missing or re.search(r"\d", t))))
    if re.search(
        r"(?:don't|do not|dont|not|never|no)\s+(?:cancel|return|switch|pay|prepaid|send back|want prepaid)|(?:return|cancel|prepaid) (?:mat|nahi)|वापस मत|வேண்டாம்.*முன்பணம்",
        t,
    ):
        f.ambiguous = True
        return f
    if not addr or re.search(r"tomorrow|kal |நாளை|कल ", t):
        schedule(t, today, f)
    d = f.details
    if addr and not (d.date_value or d.slot or deny or refuse or pay):
        address(text, f, missing)
    booking = bool(
        d.date_value
        or d.slot
        or f.invalid_date
        or re.search(
            r"reschedul|try again|another slot|delivery again|deliver later|unavailable|not home|not available|dobara|दोबारा|மீண்டும்",
            t,
        )
    )
    if sum([deny or refuse, pay, booking, addr and bool(re.search(ADDR, t))]) > 1:
        f.ambiguous = True
    if re.search(
        r"\b(?:not|don't|dont|no)\s+(?:in the )?(?:tomorrow|today|morning|evening|afternoon|that slot|this slot)|(?:kal|subah|shaam) nahi|कल नहीं|நாளை வேண்டாம்",
        t,
    ):
        f.intent = "reject_slot"
        return f
    if deny:
        f.intent = "denial"
    elif refuse:
        f.intent = "rto"
    elif pay:
        d.prepaid = True
        f.intent = "payment_question" if "?" in t else "prepaid"
    elif booking:
        f.intent = "reattempt"
    elif addr:
        f.intent = "address_update"
    elif f.correction:
        f.intent = "correction"
    evidence = [(match.start(), cue) for cue, regex in CUES if (match := re.search(regex, t))]
    f.cues = [cue for _, cue in sorted(evidence)]
    if d.slot:
        f.cues.append("slot")
    if d.date_value:
        f.cues.append("day")
    return f


CUES: list[tuple[Cue, str]] = [
    ("payment", PAY + r"|online|pay|upi"),
    ("link", r"link|लिंक|இணைப்பு"),
    ("cash", r"cash|cod|नकद|பணம்"),
    ("address", ADDR),
    ("return", REFUSE),
    ("order", r"order|ऑर्डर|ஆர்டர்"),
    ("question", r"\?|kya|can i|क्या"),
    ("availability", r"home|available|free|ghar|வீடு|घर"),
    (
        "reschedule",
        r"another|later|again|reschedul|dobara|postpone|move it|next time|बाद|आगे|பின்னர்|மறுபடி",
    ),
    ("negative", r"\bno|nahi|नहीं|இல்லை"),
    ("delivery", r"deliver|parcel|courier|डिलीवरी|டெலிவரி"),
    ("alternative", r"instead|\bor\b|ya |या |அல்லது"),
    ("correction", r"change|wrong|fix|badal|बदल|மாற்ற"),
    ("prefer", r"want|like|prefer|chahiye|चाहिए|வேண்டும்"),
]
