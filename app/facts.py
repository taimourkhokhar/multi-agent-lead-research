"""A fact and its proof. There is no AI in this file, on purpose."""
import re
from typing import Literal, TypedDict

Kind = Literal["fits", "size", "ai_chat", "closed", "other"]


class Fact(TypedDict):
    shop: str      # mugwort-clay.example
    url: str       # the page where the sentence stands
    kind: str
    claim: str     # what the agent says in short words
    sentence: str  # the proof, word for word


def same(text: str) -> str:
    """Small differences don't count: capital letters, double spaces and the shape of quotation marks."""
    text = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip(" \"'")


def is_proven(sentence: str, page: str) -> bool:
    """True only if the sentence stands on the page, word for word. One or two words are not a proof."""
    return len(sentence.split()) >= 3 and same(sentence) in same(page)


def numbers_in(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def problem_in_email(body: str, facts: list[Fact]) -> str:
    """Returns what is wrong with an email, or nothing. Every [1] must lead to a fact, and no number may be new."""
    marks = [int(n) for n in re.findall(r"\[(\d+)\]", body)]
    if not marks:
        return "The email uses no proven fact. Put a mark like [1] after the sentence that uses a fact."
    if wrong := [n for n in marks if not 1 <= n <= len(facts)]:
        return f"There is no fact number {wrong[0]}."
    if 1 not in marks:
        return "Use fact [1]. It is the reason for the email."
    known = numbers_in(" ".join(f["sentence"] + " " + f["claim"] for f in facts))
    if new := numbers_in(re.sub(r"\[\d+\]", "", body)) - known:
        return f"The number {sorted(new)[0]} is in no fact. Leave it out."
    if len(body.split()) > 130:
        return "The email is too long. Use at most 90 words."
    return ""
