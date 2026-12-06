"""The ONE place that calls OpenAI (CORE-05, NFR-LLM-01).

Rules every caller must follow (source spec section 7.3, NFR-LLM-02/03):
- Check is_configured() first and keep a rule-based fallback when it is False.
- Validate everything in `extracted_fields` in Python (enums, ZIP, territory) before using it.
- Never let the model submit a case or invent numbers that are not in the data you gave it.

Tests never reach the network: they monkeypatch `_create_completion` (chat and vision)
and `_create_moderation` (content check).
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from app.config.settings import get_settings
from app.utils.log import get_logger

logger = get_logger(__name__)

TIMEOUT_SECONDS = 30
# Free moderation model that checks text AND images (doc 04 section 3.2).
MODERATION_MODEL = "omni-moderation-latest"
FALLBACK_REPLY = "Sorry, I had trouble answering just now. Could you say that again?"


class LLMError(Exception):
    """The model could not be reached or returned something unusable."""


@dataclass
class LLMTurn:
    """One structured chat turn: a friendly reply plus fields the model found."""

    reply: str
    extracted_fields: dict[str, Any] = field(default_factory=dict)
    ready_for_report: bool = False


def is_configured() -> bool:
    return get_settings().llm_configured


def _create_completion(
    messages: list[dict[str, Any]], *, json_mode: bool, temperature: float
) -> str:
    """Make the API call and return the text. Separate so tests can replace it.

    A message's content is usually a string; vision.py sends a list of text and image parts.
    """
    settings = get_settings()
    if not settings.llm_configured:
        raise LLMError("OpenAI is not configured")
    client = OpenAI(api_key=settings.openai_api_key, timeout=TIMEOUT_SECONDS)
    kwargs: dict[str, Any] = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(
        model=settings.openai_model, messages=messages, temperature=temperature, **kwargs
    )
    return response.choices[0].message.content or ""


def _create_moderation(inputs: list[dict[str, Any]]) -> bool:
    """Call the moderation endpoint; True if any input was flagged. Separate so tests can
    replace it.

    inputs: parts like {"type": "text", "text": "..."} and
    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}.
    """
    settings = get_settings()
    if not settings.llm_configured:
        raise LLMError("OpenAI is not configured")
    client = OpenAI(api_key=settings.openai_api_key, timeout=TIMEOUT_SECONDS)
    response = client.moderations.create(model=MODERATION_MODEL, input=inputs)
    return any(result.flagged for result in response.results)


def is_flagged(inputs: list[dict[str, Any]]) -> bool:
    """True if OpenAI's moderation flags the content. Raises LLMError if the check fails."""
    try:
        return _create_moderation(inputs)
    except LLMError:
        raise
    except Exception as error:  # network, auth, rate limit...
        logger.warning("OpenAI moderation failed: %s", type(error).__name__)
        raise LLMError("OpenAI moderation failed") from error


def _parse_json(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Some replies wrap the JSON in extra words; keep only the {...} part.
        start, end = text.find("{"), text.rfind("}") + 1
        if start < 0 or end <= start:
            raise LLMError("Model reply was not JSON") from None
        try:
            data = json.loads(text[start:end])
        except json.JSONDecodeError:
            raise LLMError("Model reply was not JSON") from None
    if not isinstance(data, dict):
        raise LLMError("Model reply was not a JSON object")
    return data


def chat_json(
    system_prompt: str, messages: list[dict[str, Any]], *, temperature: float = 0.2
) -> dict[str, Any]:
    """Ask for a JSON object. Raises LLMError on any failure (caller falls back to rules)."""
    api_messages = [{"role": "system", "content": system_prompt}, *messages]
    try:
        return _parse_json(
            _create_completion(api_messages, json_mode=True, temperature=temperature)
        )
    except LLMError:
        raise
    except Exception as error:  # network, auth, rate limit...
        # Log the error TYPE only: messages may hold names, phones or addresses (NFR-PRIV-04).
        logger.warning("OpenAI call failed: %s", type(error).__name__)
        raise LLMError("OpenAI call failed") from error


def chat_turn(
    system_prompt: str, history: list[dict[str, str]], collected: dict[str, Any]
) -> LLMTurn:
    """Structured turn: {"reply", "extracted_fields", "ready_for_report"} (source 7.3)."""
    instructions = (
        f"{system_prompt}\n\n"
        f"Fields collected so far (JSON): {json.dumps(collected, default=str)}\n"
        "Respond with JSON only: "
        '{"reply": "short friendly message", "extracted_fields": {...}, '
        '"ready_for_report": false}. '
        "Only include NEW or CHANGED values in extracted_fields; leave out unknown ones."
    )
    data = chat_json(instructions, history)
    extracted = data.get("extracted_fields") or {}
    return LLMTurn(
        reply=str(data.get("reply") or FALLBACK_REPLY),
        extracted_fields={k: v for k, v in extracted.items() if v not in (None, "")}
        if isinstance(extracted, dict)
        else {},
        ready_for_report=bool(data.get("ready_for_report")),
    )


# Phrases that promise an outcome only SMUD can decide (source 6.4: eligibility is always
# PRELIMINARY). Prompts already forbid them; this check enforces it in Python (NFR-LLM-02).
APPROVAL_CLAIMS = re.compile(
    r"\b(?:you(?:'re| are| have been)? (?:approved|guaranteed)|you (?:will|'ll) (?:get|receive)"
    r"|you qualify|you(?:'re| are) eligible|guaranteed)\b",
    re.IGNORECASE,
)


def makes_approval_claim(text: str) -> bool:
    """True if the text promises approval, eligibility or a payment."""
    return bool(APPROVAL_CLAIMS.search(text or ""))


# City permit answers (CITY-308, NFR-CITY-03): only the City decides if a permit is needed.
# Never "you don't need a permit" as a fact, never approval, never a fee amount.
PERMIT_CLAIMS = re.compile(
    r"\b(?:you (?:do not|don't|dont) need (?:a |any )?permits?"
    r"|no permits? (?:is |are )?(?:needed|required)"
    r"|permits? (?:is |are )?not (?:needed|required)"
    r"|(?:does not|doesn't|won't|will not) (?:need|require) (?:a |any )?permits?"
    r"|approved|guarantee[ds]?|you can skip)\b",
    re.IGNORECASE,
)
# Any dollar amount. Permit text must never quote a fee (doc 04 section 6.1).
DOLLAR_AMOUNT = re.compile(r"\$\s*\d[\d,]*(?:\.\d+)?")


def makes_permit_claim(text: str) -> bool:
    """True if permit text promises an outcome, approval or a fee (CITY-308).

    Also catches the SMUD approval phrases, so one check covers both.
    """
    text = text or ""
    return bool(
        PERMIT_CLAIMS.search(text) or DOLLAR_AMOUNT.search(text) or makes_approval_claim(text)
    )


# City grant answers (CITY-410, NFR-CITY-03): the City Council decides awards, never the app.
GRANT_CLAIMS = re.compile(
    r"\b(?:you (?:will|'ll) (?:receive|get|be awarded|be funded)"
    r"|you(?:'re| are| have been)? (?:awarded|funded|approved)"
    r"|you qualify|will be (?:funded|approved|awarded)|approved|guarantee[ds]?)\b",
    re.IGNORECASE,
)
# Dates written like "March 13, 2026", "Mar 13", "2026-03-13" or "3/13/2026".
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_TEXT = re.compile(
    rf"\b{_MONTHS}\s+\d{{1,2}}(?:,?\s*\d{{4}})?\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}/\d{{1,2}}/\d{{2,4}}\b",
    re.IGNORECASE,
)


def makes_grant_claim(text: str) -> bool:
    """True if grant text promises funding, an award or approval (CITY-410)."""
    text = text or ""
    return bool(GRANT_CLAIMS.search(text) or makes_approval_claim(text))


def _money_value(raw: str) -> str:
    """ "$5,000.00" -> "5000" so the same amount written two ways still matches."""
    digits = raw.replace("$", "").replace(",", "").strip()
    return digits[:-3] if digits.endswith(".00") else digits


def unsupported_facts(text: str, facts: str) -> list[str]:
    """Dollar amounts and dates in AI text that do NOT appear in the facts we gave it.

    facts: all the text the model was allowed to use (data plus the user's own answers).
    An empty list means every amount and date is backed by the facts (CITY-410 AC2).
    """
    known_money = {_money_value(m) for m in re.findall(r"\$?\s*\d[\d,]*(?:\.\d+)?", facts)}
    missing = [m for m in DOLLAR_AMOUNT.findall(text or "") if _money_value(m) not in known_money]
    facts_lower = (facts or "").lower()
    missing += [d for d in DATE_TEXT.findall(text or "") if d.lower() not in facts_lower]
    return missing


def complete_text(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.3,
    forbid_claims: bool = False,
) -> str:
    """Plain-text answer (e.g. explaining search results). Raises LLMError on failure.

    forbid_claims=True: a reply that promises approval or eligibility counts as a failure,
    so the caller shows its rule-based text instead.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    try:
        text = _create_completion(messages, json_mode=False, temperature=temperature).strip()
    except LLMError:
        raise
    except Exception as error:
        logger.warning("OpenAI call failed: %s", type(error).__name__)
        raise LLMError("OpenAI call failed") from error
    if forbid_claims and makes_approval_claim(text):
        logger.info("Assistant reply dropped: it promised approval or eligibility")
        raise LLMError("Reply made an approval claim")
    return text
