"""How one person's name is shown to other people in tours, chat, ledgers and communities (#312).

An account name is free text. Older accounts may hold their sign-in email there, and many Bangladeshi names start
with an honorific ("Md. Rafi Hasan"), so the first word alone can expose an address or tell nobody apart.

- ``public_name``: the full name, or "Member" when it holds an email address.
- ``short_name``: the given name: leading honorifics are skipped, then the first remaining word.
- ``short_labels``: short names for one group; people whose short names clash get the next initial ("Abdullah S.").
- ``distinct_labels``: the same, and whoever still clashes is numbered ("Rafi (2)"), so no two people look alike.
"""

import re
import unicodedata
from collections.abc import Hashable, Iterable

from app.auth.validation import DELETED_MEMBER

MEMBER = "Member"  # shown instead of an email address; the member is asked to choose a name
MAX_LABEL = 60

_HONORIFICS = frozenset(
    {
        "md", "mohammad", "mohammed", "muhammad", "mohamad", "mohd", "mst", "mosammat", "sk", "sheikh", "shaikh",
        "dr", "mr", "mrs", "ms", "miss", "prof", "engr",
        "মো", "মোঃ", "মোহাম্মদ", "মুহাম্মদ", "মোহাম্মাদ", "মোছা", "মোছাঃ", "মোসাম্মৎ", "মোসাঃ", "শেখ", "ডা", "ডাঃ", "ড", "মিসেস", "জনাব",
    }
)
_GLUED = re.compile(r"^(md|mst|dr|mr|mrs|ms|sk|prof|engr|মো|মোছা|মোসা|ডা|ড)[.:](?=\S)", re.IGNORECASE)  # "Md.Rafi"


def _is_honorific(word: str) -> bool:
    return unicodedata.normalize("NFC", word).strip(".:,").casefold() in _HONORIFICS


def _words(name: str | None) -> list[str]:
    words: list[str] = []
    for word in unicodedata.normalize("NFC", name or "").split():
        glued = _GLUED.match(word)
        words += [glued.group(0), word[glued.end() :]] if glued else [word]
    start = 0
    while start < len(words) - 1 and _is_honorific(words[start]):  # a name that is only honorifics keeps its last word
        start += 1
    return words[start:]


def is_only_honorific(name: str) -> bool:
    """True for what the old rule made of "Md. Rafi": a line that says "Md." names nobody."""
    return name.endswith(".") and _is_honorific(name)


def public_name(name: str | None, fallback: str = MEMBER) -> str:
    cleaned = " ".join((name or "").split())
    return MEMBER if "@" in cleaned else (cleaned or fallback)


def short_name(name: str | None, fallback: str = "Traveller") -> str:
    if name == DELETED_MEMBER:
        return DELETED_MEMBER
    if "@" in (name or ""):
        return MEMBER
    words = _words(name)
    return words[0][:MAX_LABEL] if words else fallback


def _with_initial(name: str | None, short: str) -> str:
    words = _words(name)
    if short in (MEMBER, DELETED_MEMBER) or len(words) < 2:
        return short
    initial = words[1][:1]
    for mark in words[1][1:]:  # a Bangla initial keeps its vowel sign
        if not unicodedata.category(mark).startswith("M"):
            break
        initial += mark
    return f"{short[: MAX_LABEL - len(initial) - 2]} {initial}."


def name_key(label: str) -> str:
    """The form two names are compared in: NFC, trimmed, inner whitespace collapsed, case-folded."""
    return " ".join(unicodedata.normalize("NFC", label).split()).casefold()


def distinct_label(label: str, taken: set[str]) -> str:
    """``label`` if nobody has it yet, otherwise the first free ``label (n)``, n from 2, within 60 characters."""
    if name_key(label) not in taken:
        return label
    n = 2
    while True:
        suffix = f" ({n})"
        candidate = label[: MAX_LABEL - len(suffix)].rstrip() + suffix
        if name_key(candidate) not in taken:
            return candidate
        n += 1


def short_labels[K: Hashable](people: Iterable[tuple[K, str | None]]) -> dict[K, str]:
    """Short names; an initial is added only inside a clash, and only when it tells somebody apart."""
    full = dict(people)
    short = {key: short_name(name) for key, name in full.items()}
    groups: dict[str, list[K]] = {}
    for key, label in short.items():
        groups.setdefault(name_key(label), []).append(key)
    for keys in groups.values():
        longer = {key: _with_initial(full[key], short[key]) for key in keys}
        if len({name_key(label) for label in longer.values()}) > 1:
            short.update(longer)
    return short


def distinct_labels[K: Hashable](people: Iterable[tuple[K, str | None]]) -> dict[K, str]:
    """``short_labels`` with no two alike, in the order given. Deleted members all read the same, on purpose."""
    seen: set[str] = set()
    out: dict[K, str] = {}
    for key, label in short_labels(people).items():
        out[key] = label if label == DELETED_MEMBER else distinct_label(label, seen)
        seen.add(name_key(out[key]))
    return out


def stored_forms(name: str | None, *, group: int = 30) -> set[str]:
    """Every way an automatic chat line may have named this person, so that account deletion can take it out."""
    short = short_name(name)
    first_word = (name or "").strip().split(" ")[0] or "Traveller"  # the rule until #312
    bases = {short, first_word, _with_initial(name, short)}
    return bases | {f"{base} ({n})" for base in bases for n in range(2, group + 1)}
