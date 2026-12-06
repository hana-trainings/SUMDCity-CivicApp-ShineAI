"""Recycling helper chat (RanchoGreen, doc 04 section 5). Plain Python: no Streamlit here.

Flow for a typed message (doc 04 section 5.2):
1. Safety note first (CITY-204): rule-based, before anything else, works without a key.
2. Match the items list in waste_guide.json (name + aliases). Found -> answer ONLY from
   the data. No AI call, so this works without an OpenAI key (CITY-201 AC2).
3. No match -> content check of the text, then ONE AI call that picks a bin and names the
   item (CITY-202). If that name is in the data, the data's bin wins.
4. The AI is unsure, failed or not set up -> the five bins as chips, plus "I'm not sure"
   (which shows the bin guide).
5. Every answer is a short sentence plus an answer card built from the data (CITY-203),
   then "Was this helpful?" chips that only get a thank-you.

Photos (handle_photo): image prep -> content check -> vision with the five bin ids -> the
same checks as step 3 and 4.
"""

import hashlib
from typing import Any
from uuid import uuid4

from app.models.chat import ChatState, Choice, chips
from app.models.city_green import BinGuess, WasteItem
from app.services import images, moderation
from app.services.city import green_ai, waste

TOPIC = "recycling and trash"  # for the "I can only help with ..." message
START_CHIPS = chips("Pizza box", "Battery", "Old phone", "Plastic bag")
GREETING = (
    "Hi! Tell me what you want to throw away, or add a photo, and I'll tell you which "
    "cart or drop-off site it goes to. What item do you have?"
)
NEXT_QUESTION = "What else can I help you sort?"
NOT_SURE = "I'm not sure"
NOT_RIGHT = "That's not right"
PHOTO_USER_TEXT = "I added a photo."


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(GREETING, choices=START_CHIPS)
    state.step = "item"
    # A new token after "Start over" gives the page a fresh, empty photo input.
    state.data["photo_token"] = uuid4().hex[:8]
    return state


def respond(state: ChatState, text: str) -> None:
    if state.step == "choose_bin" and _answer_choose_bin(state, text):
        return
    if state.step == "feedback" and _acknowledge_feedback(state, text):
        return
    if text == NOT_RIGHT:
        ask_bin(state, state.data.get("last_item", ""))
        return
    item = waste.find_item(text)
    shown = safety_first(state, waste.safety_lines(text, item))
    if item is not None:
        answer_item(state, item)
        return
    _guess_typed_item(state, text, shown)


def handle_photo(state: ChatState, photo: bytes) -> None:
    """A new photo starts a new turn. The page calls this on every run while a photo is
    in the input, so each photo is handled only once (remembered by a fingerprint; the
    photo itself is never stored, NFR-IMG-02)."""
    fingerprint = hashlib.sha256(photo).hexdigest()
    seen = state.data.setdefault("seen_photos", [])
    if fingerprint in seen:
        return
    seen.append(fingerprint)
    state.add_user(PHOTO_USER_TEXT)
    try:
        jpeg = images.prepare(photo)
    except images.ImageError as error:
        state.add_assistant(str(error))  # already a friendly message
        return
    check = moderation.check_content(image=jpeg)
    if not check.allowed:
        # Flagged -> polite redirect. No key or check failed -> "please describe it in words".
        flagged = check.reason == "flagged"
        state.add_assistant(moderation.flagged_message(TOPIC) if flagged else check.message)
        return
    use_guess(state, green_ai.guess_from_photo(jpeg))


def _guess_typed_item(state: ChatState, text: str, shown: list[str]) -> None:
    """Not in the data: content check, then the AI step (CITY-202)."""
    check = moderation.check_content(text=text)
    if not check.allowed:
        state.add_assistant(moderation.flagged_message(TOPIC))
        return
    if not check.ai_ok:  # no key, or the check failed: rule-based only, so the user picks
        ask_bin(state, "")
        return
    use_guess(state, green_ai.guess_from_text(text), shown)


def use_guess(state: ChatState, guess: BinGuess, shown: list[str] | None = None) -> None:
    """Turn the AI's guess into an answer. The data always wins over the AI."""
    shown = shown or []
    item = waste.find_item(guess.item) if guess.item else None
    if item is not None:  # CITY-202 AC3: the item is in our data, so use the data's bin
        safety_first(state, waste.safety_lines(guess.item, item), shown)
        answer_item(state, item, seen_as=guess.item)
        return
    if guess.unsure:
        ask_bin(state, guess.item)
        return
    safety_first(state, waste.safety_lines(guess.item, bin_id=guess.bin), shown)
    _answer_ai_bin(state, guess)


def safety_first(state: ChatState, lines: list[str], shown: list[str] | None = None) -> list[str]:
    """Add the safety note as its own message BEFORE the answer (CITY-204).

    `shown` holds lines already shown this turn, so nothing is said twice.
    Returns every line shown so far.
    """
    shown = list(shown or [])
    new = [line for line in lines if line not in shown]
    if waste.CALL_911_NOW in shown and waste.CALL_911_IF in new:
        new.remove(waste.CALL_911_IF)
    if new:
        bullets = "\n".join(f"- {line}" for line in new)
        state.add_assistant(f":material/warning: **Safety first**\n\n{bullets}")
    return shown + new


def answer_item(state: ChatState, item: WasteItem, seen_as: str = "") -> None:
    """Answer from the data only: the item's bin, tip, programs and sites.

    seen_as: the AI's name for the item (photo or unknown text), so the user can correct it.
    """
    intro = f"This looks like **{seen_as}**. " if seen_as else ""
    intro += f"**{item.name.capitalize()}** goes to **{waste.bin_label(item.bin)}**."
    _send_answer(state, intro, item.bin, item.name, item=item, from_ai=bool(seen_as))


def _answer_ai_bin(state: ChatState, guess: BinGuess) -> None:
    """The AI's bin for an item that is not in our data. Everything else comes from data."""
    name = f"**{guess.item}**" if guess.item else "this item"
    intro = f"This looks like {name}. I think it goes to **{waste.bin_label(guess.bin)}**."
    _send_answer(state, intro, guess.bin, guess.item, from_ai=True)


def answer_block(
    state: ChatState, bin_id: str, item_name: str, item: WasteItem | None = None
) -> dict[str, Any]:
    """Everything the answer card shows (CITY-203), taken from the data files.

    E-waste and hazardous answers also list curbside programs and drop-off sites. When an
    item has no matching site, the hauler's phone is shown so the user can ask.
    """
    info = waste.bin_info(bin_id)
    words = item.words if item is not None else [item_name]
    no_dropoff = item.no_dropoff if item is not None else False
    programs, sites, help_contact = [], [], None
    if bin_id in waste.DROPOFF_BINS:
        programs = [{"name": p["name"], "how": p["how"]} for p in waste.programs_for(bin_id, item)]
        sites = [
            {key: site[key] for key in ("name", "address", "hours", "phone", "limits")}
            for site in waste.dropoffs_for(words, no_dropoff)
        ]
        if bin_id == "hazardous" and not sites and not no_dropoff:
            hauler = waste.hauler_contact()
            help_contact = {"name": hauler["name"], "phone": hauler["phone"]}
    return {
        "type": "green_answer",
        "id": len(state.messages),  # makes widget keys unique per answer
        "title": (item_name or "Your item").capitalize(),
        "bin": bin_id,
        "bin_label": waste.bin_label(bin_id),
        "bin_icon": info.get("icon", "info"),
        "tip": item.tip if item is not None else "",
        "rules": info["rules"],
        "schedule": info.get("schedule", ""),
        "inferred": (item.inferred or "") if item is not None else "",
        "programs": programs,
        "sites": sites,
        "no_dropoff": no_dropoff,
        "help_contact": help_contact,
        "source_url": info["source_url"],
        "last_updated": waste.guide()["last_updated"],
        "ask_feedback": True,
    }


def _send_answer(
    state: ChatState,
    intro: str,
    bin_id: str,
    item_name: str,
    *,
    item: WasteItem | None = None,
    from_ai: bool = False,
) -> None:
    """One answer message: a short sentence, the answer card, "Was this helpful?" chips."""
    state.step = "feedback"
    state.data["last_item"] = item_name
    choices = chips("Yes", "No")
    if from_ai:  # the user can always correct the AI (doc 04 section 3.3)
        choices += chips(NOT_RIGHT)
    state.add_assistant(intro, choices=choices, block=answer_block(state, bin_id, item_name, item))


def _acknowledge_feedback(state: ChatState, text: str) -> bool:
    """ "Was this helpful?" Yes/No only gets a thank-you; nothing is saved."""
    answer = waste.normalize(text)
    if answer not in ("yes", "no"):
        return False
    state.step = "item"
    if answer == "yes":
        reply = f"Great, thanks for letting me know! {NEXT_QUESTION}"
    else:
        reply = (
            "Thanks for telling me. The official guide link on the card has more details. "
            f"{NEXT_QUESTION}"
        )
    state.add_assistant(reply, choices=START_CHIPS)
    return True


def bin_chips() -> list[Choice]:
    """One chip per bin: shows the label, sends the bin id."""
    return [Choice(label=waste.bin_label(bin_id), value=bin_id) for bin_id in waste.bin_ids()]


def ask_bin(state: ChatState, item_name: str) -> None:
    """The user chooses the bin (CITY-202 AC2): five bin chips plus "I'm not sure"."""
    state.step = "choose_bin"
    state.data["pending_item"] = item_name
    what = f"**{item_name}**" if item_name else "that"
    state.add_assistant(
        f"I'm not sure where {what} goes. Which one do you think?",
        choices=[*bin_chips(), *chips(NOT_SURE)],
    )


def bin_from_answer(text: str) -> str | None:
    """The bin id from a chip (sends the id) or a typed id or label, else None."""
    norm = waste.normalize(text)
    for bin_id in waste.bin_ids():
        if norm in (waste.normalize(bin_id), waste.normalize(waste.bin_label(bin_id))):
            return bin_id
    return None


def _answer_choose_bin(state: ChatState, text: str) -> bool:
    """Handle an answer to "Which one do you think?". False: treat it as a new item."""
    if waste.normalize(text) == waste.normalize(NOT_SURE):
        show_bin_guide(state)
        return True
    bin_id = bin_from_answer(text)
    if bin_id is None:
        return False
    item_name = state.data.get("pending_item", "")
    safety_first(state, waste.safety_lines(item_name, bin_id=bin_id))
    what = f"**{item_name}**" if item_name else "your item"
    intro = f"OK! Here's how **{waste.bin_label(bin_id)}** works, so you can check it fits {what}."
    _send_answer(state, intro, bin_id, item_name)
    return True


def show_bin_guide(state: ChatState) -> None:
    """ "I'm not sure" -> a short guide to every bin from the data, then the bin chips again."""
    state.step = "choose_bin"
    guide = []
    for bin_id in waste.bin_ids():
        info = waste.bin_info(bin_id)
        guide.append(
            {
                "id": bin_id,
                "label": waste.bin_label(bin_id),
                "icon": info.get("icon", "info"),
                "rules": info["rules"],
                "yes": list(info.get("yes", [])),
            }
        )
    state.add_assistant(
        "Here's a quick guide to each cart. Which one do you think fits?",
        choices=bin_chips(),
        block={"type": "green_bin_guide", "id": len(state.messages), "bins": guide},
    )
