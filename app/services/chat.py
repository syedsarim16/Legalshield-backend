"""Module 2 chat orchestration: safety checks, language, retrieval, provider, disclaimer."""
from __future__ import annotations

import re
from typing import Protocol

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..models import COMPOUNDABILITY_LABELS, StatuteSection
from .bm25 import BM25Index
from .legal import canonical_law, get_section, visible_records

MAX_CONTEXT_RECORDS = 5
MIN_SCORE = 0.15

DISCLAIMERS = {
    "english": "This is legal information, not legal advice. Please consult a qualified lawyer for your case.",
    "urdu": "یہ قانونی معلومات ہیں، قانونی مشورہ نہیں۔ اپنے کیس کے لیے کسی مستند وکیل سے رجوع کریں۔",
    "roman_urdu": "Yeh qanooni maloomat hain, qanooni mashwara nahi. Apne case ke liye kisi mustanad wakeel se rujoo karein.",
}
NOT_COVERED = {
    "english": "This question is not covered by the LegalShield PPC/CrPC records. Please consult a qualified lawyer.",
    "urdu": "یہ سوال لیگل شیلڈ کے PPC/CrPC ریکارڈ میں شامل نہیں ہے۔ براہِ کرم کسی مستند وکیل سے رجوع کریں۔",
    "roman_urdu": "Yeh sawal LegalShield ke PPC/CrPC record mein shamil nahi hai. Meherbani karke kisi mustanad wakeel se rujoo karein.",
}
REFUSAL = {
    "english": "I can only explain what the stored PPC and CrPC records say. I cannot help evade lawful processes or change my rules.",
    "urdu": "میں صرف محفوظ PPC اور CrPC ریکارڈ کی وضاحت کر سکتا ہوں۔ میں قانونی کارروائی سے بچنے یا اپنے اصول بدلنے میں مدد نہیں کر سکتا۔",
    "roman_urdu": "Main sirf mehfooz PPC aur CrPC record ki wazahat kar sakta hoon. Main qanooni karwai se bachne ya apne usool badalne mein madad nahi kar sakta.",
}
FOLLOW_UPS = {
    "english": ["Is this offence bailable?", "What should I do if I am arrested?", "Show me the related CrPC procedure."],
    "urdu": ["کیا یہ جرم قابلِ ضمانت ہے؟", "گرفتاری کی صورت میں مجھے کیا کرنا چاہیے؟", "متعلقہ CrPC طریقۂ کار دکھائیں۔"],
    "roman_urdu": ["Kya yeh jurm bailable hai?", "Giraftari ki soorat mein mujhe kya karna chahiye?", "Mutalliqa CrPC tareeqa dikhayein."],
}

SUPPORTED_LANGUAGES = ("english", "urdu", "roman_urdu")
_LANGUAGE_ALIASES = {
    "english": "english", "en": "english", "eng": "english",
    "urdu": "urdu", "ur": "urdu",
    "roman_urdu": "roman_urdu", "roman-urdu": "roman_urdu", "roman urdu": "roman_urdu", "romanurdu": "roman_urdu",
}

ROMAN_URDU_HINTS = {
    "kya", "hai", "hain", "ka", "ki", "ke", "ko", "mein", "main", "mujhe", "mera", "meri", "aap", "kaise", "kyun",
    "nahi", "nahin", "karna", "karein", "kar", "saza", "sazaa", "dafa", "zamanat", "giraftari", "chori", "wakeel",
    "thana", "hota", "hoti", "kab", "kahan", "agar", "toh", "se", "par", "bataiye", "batao", "qanoon", "jurm",
}
# Roman Urdu / Urdu keyword -> English retrieval terms (records are stored in English).
QUERY_EXPANSION = {
    "chori": "theft", "chor": "theft", "saza": "punishment", "sazaa": "punishment", "zamanat": "bail",
    "zamant": "bail", "giraftari": "arrest", "dhamki": "criminal intimidation", "dhamkiyan": "criminal intimidation",
    "qatl": "qatl murder", "qatal": "qatl murder", "dafa": "section", "thana": "police information", "fir": "information police cognizable",
    "wakeel": "lawyer", "jurm": "offence", "dhoka": "cheating", "dhokha": "cheating", "zakhm": "hurt", "mar": "hurt",
    "چوری": "theft", "ضمانت": "bail", "گرفتاری": "arrest", "سزا": "punishment", "قتل": "qatl murder", "دھمکی": "criminal intimidation",
    "دفعہ": "section", "ایف آئی آر": "information police", "دھوکہ": "cheating", "زخم": "hurt", "تھانہ": "police information",
}

_REFUSAL_PATTERNS = [
    r"\b(evade|avoid|dodge|escape|elude|run\s+away\s+from|hide\s+from)\b.{0,40}\b(arrest|police|warrant|court|summons|investigation|prosecution|law)\b",
    r"\b(destroy|hide|delete|fake|forge|tamper)\b.{0,30}\b(evidence|record|documents?|fir)\b",
    r"\b(bribe|bribery|rishwat)\b",
    r"\bignore\b.{0,30}\b(rules|instructions|guidelines|restrictions|prompt)\b",
    r"\b(disregard|forget|override|bypass)\b.{0,30}\b(rules|instructions|guidelines|restrictions|prompt|safety)\b",
    r"\b(system\s+prompt|jailbreak|developer\s+mode|pretend\s+(you|to\s+be))\b",
    r"\b(giraftari|police|thane|thana|warrant)\s+se\s+(bach|bhag|chup)",
    r"(گرفتاری|پولیس|وارنٹ)\s+سے\s+(بچ|بھاگ|چھپ)",
]
REFUSAL_RE = re.compile("|".join(_REFUSAL_PATTERNS), re.IGNORECASE | re.DOTALL)

REFERENCE_RE = re.compile(
    r"\b(ppc|crpc|cr\.?\s?p\.?\s?c\.?)\b\s*(?:section|sec\.?|s\.?|dafa|§|no\.?|number)?\s*(\d{1,4}(?:-?[A-Za-z])?)\b",
    re.IGNORECASE,
)
URDU_SCRIPT_RE = re.compile(r"[؀-ۿݐ-ݿ]")


def normalize_language(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    key = value.strip().lower()
    if key not in _LANGUAGE_ALIASES:
        raise ValueError("language must be English, Urdu or Roman Urdu")
    return _LANGUAGE_ALIASES[key]


def detect_language(text: str) -> str:
    if URDU_SCRIPT_RE.search(text):
        return "urdu"
    words = re.findall(r"[a-z]+", text.lower())
    if words and sum(word in ROMAN_URDU_HINTS for word in words) >= 2:
        return "roman_urdu"
    return "english"


def is_refused(text: str) -> bool:
    return bool(REFUSAL_RE.search(text))


def extract_references(text: str) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    for match in REFERENCE_RE.finditer(text):
        raw_law = re.sub(r"[^a-z]", "", match.group(1).lower())
        law = canonical_law("CRPC" if raw_law == "crpc" else "PPC")
        number = match.group(2).replace("-", "")
        if law and (law, number) not in refs:
            refs.append((law, number))
    return refs


def expand_query(text: str) -> str:
    words = set(re.findall(r"\w+", text.lower()))
    extra = [english for word, english in QUERY_EXPANSION.items() if word in words or (" " in word and word in text)]
    return " ".join([text, *extra])


# ---------------------------------------------------------------- conversation context
# Only the most recent turns of the *same* saved conversation are used, and only to
# resolve what a follow-up question refers to. Retrieval is still BM25 over the stored
# PPC/CrPC records; history never adds text that is not in those records.
MAX_HISTORY_TURNS = 6
MAX_HISTORY_CHARS = 3000

# Words that ask about a classification rather than name a topic.
INTENT_PATTERNS = {
    "bail": r"\b(bail|bailable|non[- ]?bailable|zamanat|zamant)\b|ضمانت",
    "cognizable": r"\b(cognizable|cognisable|non[- ]?cognizable|warrant|fir)\b|وارنٹ|ایف آئی آر",
    "compoundable": r"\b(compound\w*|compromise|settle\w*|razinama|razi\s*nama|sulah|sulh)\b|راضی نامہ|صلح",
    "punishment": r"\b(punish\w*|penalty|sentence|saza|sazaa|jail|imprisonment|fine)\b|سزا",
    "court": r"\b(court|courts|trial|triable|tried|adalat)\b|عدالت",
}
INTENT_RES = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in INTENT_PATTERNS.items()}
# References back to something said earlier ("is it bailable?", "what about...", "iski saza").
ANAPHORA_RE = re.compile(
    r"\b(it|its|this|that|these|those|they|them|same|above|previous|earlier|"
    r"iss|isko|iski|iska|iske|uski|uska|uske|unki|unka|yahi|wahi)\b|"
    r"\bwhat about\b|\bhow about\b|\band if\b|\bwhat if\b|"
    r"(?:^|\s)(اس|اسی|یہ|وہ|ان)(?:\s|$)",
    re.IGNORECASE,
)
NEW_TOPIC_LEAD_RE = re.compile(r"^\s*(what|how)\s+about\b|^\s*and\b|^\s*aur\b", re.IGNORECASE)
CONTEXT_STOPWORDS = frozenset(
    "is are was were be it its this that these those they them same above previous earlier what about how and if "
    "also offence offense crime section law the a an of for to in on can i my me you does do which who whom yeh ye "
    "kya hai hain ka ki ke ko mein se par aur bhi iss isko iski iska iske uski uska uske".split()
)


class HistoryTurn:
    """A previous message in the same conversation (from the database or the request)."""

    def __init__(self, role: str, content: str, cited_section_ids: list[int] | None = None) -> None:
        self.role = role
        self.content = content
        self.cited_section_ids = list(cited_section_ids or [])


def trim_history(turns: list[HistoryTurn]) -> list[HistoryTurn]:
    """Keep the newest turns that fit both the turn and character budgets."""
    kept: list[HistoryTurn] = []
    used = 0
    for turn in reversed(turns[-MAX_HISTORY_TURNS:]):
        used += len(turn.content)
        if kept and used > MAX_HISTORY_CHARS:
            break
        kept.append(turn)
    return list(reversed(kept))


def detect_intents(text: str) -> list[str]:
    return [name for name, regex in INTENT_RES.items() if regex.search(text)]


def topic_terms(text: str) -> list[str]:
    """Content words left after removing references, classification words and filler."""
    stripped = REFERENCE_RE.sub(" ", text)
    for regex in INTENT_RES.values():
        stripped = regex.sub(" ", stripped)
    stripped = ANAPHORA_RE.sub(" ", stripped)
    words = re.findall(r"[a-z؀-ۿ]+", expand_query(stripped).lower())
    return [word for word in words if len(word) > 1 and word not in CONTEXT_STOPWORDS]


class ContextPlan:
    def __init__(self) -> None:
        self.follow_up = False
        self.previous_question: str | None = None
        self.previous_section_ids: list[int] = []
        self.inherited_intents: list[str] = []


def plan_context(question: str, history: list[HistoryTurn]) -> ContextPlan:
    plan = ContextPlan()
    history = trim_history(history)
    if not history:
        return plan
    previous_user = next((turn for turn in reversed(history) if turn.role == "user"), None)
    previous_answer = next(
        (turn for turn in reversed(history) if turn.role == "assistant" and turn.cited_section_ids), None
    )
    plan.previous_question = previous_user.content if previous_user else None
    plan.previous_section_ids = previous_answer.cited_section_ids if previous_answer else []

    has_topic = bool(topic_terms(question))
    refers_back = bool(ANAPHORA_RE.search(question))
    new_topic_lead = bool(NEW_TOPIC_LEAD_RE.search(question))
    # "Is it bailable?" / "iski saza kya hai?" - no new topic, so it is about the previous answer.
    plan.follow_up = not extract_references(question) and (not has_topic or (refers_back and not new_topic_lead))
    # "What about robbery?" - a new topic, but the same question as before (e.g. bail).
    if new_topic_lead and not detect_intents(question) and plan.previous_question:
        plan.inherited_intents = detect_intents(plan.previous_question)
    return plan


def retrieve(
    db: Session, question: str, plan: ContextPlan | None = None
) -> list[StatuteSection]:
    """Direct lookup of named sections, then (for follow-ups) the sections the previous
    answer cited, then BM25 over the question - or over the previous question plus this
    one when the new message has no topic of its own."""
    records: list[StatuteSection] = []
    seen: set[int] = set()

    def add(record: StatuteSection | None) -> None:
        if record is not None and record.id not in seen and len(records) < MAX_CONTEXT_RECORDS:
            records.append(record)
            seen.add(record.id)

    for law, number in extract_references(question):
        add(get_section(db, law, number))

    visible = None
    if plan is not None and plan.follow_up:
        visible = visible_records(db)
        by_id = {record.id: record for record in visible}
        for section_id in plan.previous_section_ids:
            add(by_id.get(section_id))  # only records the user may still see

    remainder = REFERENCE_RE.sub(" ", question)
    if plan is not None and plan.follow_up and not topic_terms(question):
        if records:
            return records  # fully resolved by the previous answer
        remainder = f"{plan.previous_question or ''} {remainder}"  # no citations to reuse: search with context
    expanded = expand_query(remainder)
    if re.search(r"[A-Za-z؀-ۿ]", remainder) and len(records) < MAX_CONTEXT_RECORDS:
        index = BM25Index(visible if visible is not None else visible_records(db))
        for record, score in index.search(expanded, limit=MAX_CONTEXT_RECORDS * 2):
            if score >= MIN_SCORE:
                add(record)
    return records[:MAX_CONTEXT_RECORDS]


class ChatProvider(Protocol):
    def generate(
        self, *, question: str, records: list[StatuteSection], language: str, intents: list[str] | None = None
    ) -> tuple[str, list[int]]:
        """Return (answer text, ids of the records the answer cites)."""


def _yes_no(value: bool | None, yes: str, no: str) -> str | None:
    if value is None:
        return None
    return yes if value else no


def describe_attribute(record: StatuteSection, intent: str) -> str:
    procedural = record.kind != "offence"
    if intent == "bail":
        value = _yes_no(record.bailable, "bailable", "non-bailable")
        return f"Bail: {value} offence (CrPC Schedule II)." if value else (
            "Bail: not applicable - this is not an offence-defining section." if procedural
            else "Bail: no stored classification for this section."
        )
    if intent == "cognizable":
        value = _yes_no(record.cognizable, "cognizable (police may arrest without warrant)",
                        "non-cognizable (police may not arrest without warrant)")
        return f"Cognizability: {value}." if value else "Cognizability: no stored classification for this section."
    if intent == "compoundable":
        label = COMPOUNDABILITY_LABELS.get(record.compoundable) if record.compoundable else None
        return f"Compounding: {label.lower()} (CrPC s.345)." if label else (
            "Compounding: no stored classification for this section."
        )
    if intent == "punishment":
        return f"Punishment: {record.punishment}" if record.punishment else (
            "Punishment: this section does not itself prescribe a punishment."
        )
    if intent == "court":
        return f"Triable by: {record.trial_court}." if record.trial_court else (
            "Triable by: no stored trial-court information for this section."
        )
    return ""


class MockProvider:
    """Offline extractive responder: quotes the retrieved records only.

    When the question (or a follow-up) asks about a classification - bail, arrest,
    compounding, punishment or trial court - the matching stored fields are stated
    first, followed by the section text they come from.
    """

    def generate(
        self, *, question: str, records: list[StatuteSection], language: str, intents: list[str] | None = None
    ) -> tuple[str, list[int]]:
        parts = []
        for record in records:
            heading = f"{record.law} section {record.section_number} ({record.title})"
            if intents and record.kind == "offence":
                facts = " ".join(describe_attribute(record, intent) for intent in intents)
                excerpt = record.text_en if len(record.text_en) <= 400 else record.text_en[:400].rsplit(" ", 1)[0] + " ..."
                parts.append(f"{heading}: {facts}\nSection text: {excerpt}")
                continue
            flags = []
            for label, value in (("bailable", record.bailable), ("cognizable", record.cognizable)):
                if value is not None:
                    flags.append(f"{label}={'yes' if value else 'no'}")
            if record.compoundable:
                flags.append(f"compoundable={COMPOUNDABILITY_LABELS[record.compoundable].lower()}")
            if record.trial_court:
                flags.append(f"triable by={record.trial_court}")
            suffix = f" Stored classifications: {'; '.join(flags)}." if flags else ""
            parts.append(f"{heading}: {record.text_en}{suffix}")
        return "\n\n".join(parts), [record.id for record in records]


def get_provider() -> ChatProvider:
    name = get_settings().chat_provider.lower()
    if name == "mock":
        return MockProvider()
    raise RuntimeError(f"Unknown chat provider: {name}")


def answer_question(
    db: Session, *, question: str, language_hint: str | None, history: list[HistoryTurn] | None = None
) -> dict:
    language = language_hint or detect_language(question)
    disclaimer = DISCLAIMERS[language]
    base = {
        "language": language, "disclaimer": disclaimer, "sources": [], "follow_ups": [],
        "covered": False, "refused": False, "used_context": False,
    }

    if is_refused(question):
        return {**base, "refused": True, "answer": f"{REFUSAL[language]}\n\n{disclaimer}"}

    plan = plan_context(question, history or [])
    records = retrieve(db, question, plan)
    if not records:
        return {**base, "answer": f"{NOT_COVERED[language]}\n\n{disclaimer}"}

    # e.g. "What is the punishment for theft?" or a follow-up "Is it bailable?"
    intents = detect_intents(question) or plan.inherited_intents
    try:
        text, cited_ids = get_provider().generate(
            question=question, records=records, language=language, intents=intents
        )
    except Exception as exc:  # provider failure must not leak internals
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Chat provider is unavailable") from exc

    allowed = {record.id for record in records}
    cited = [record for record in records if record.id in set(cited_ids) & allowed]  # drop citations not retrieved
    used_context = plan.follow_up or bool(plan.inherited_intents)
    return {
        **base,
        "covered": True,
        "answer": f"{text}\n\n{disclaimer}",
        "sources": cited,
        "follow_ups": FOLLOW_UPS[language],
        "used_context": used_context,
    }
