
import re


# Common abbreviations that should not automatically
# terminate a sentence.

ABBREVIATIONS = frozenset({
    "mr.",
    "mrs.",
    "ms.",
    "dr.",
    "prof.",
    "sr.",
    "jr.",
    "vs.",
    "e.g.",
    "i.e.",
    "fig.",
    "no.",
    "approx.",
    "dept.",
    "inc.",
    "ltd.",
    "etc.",
})


SENTENCE_BOUNDARY = re.compile(
    r"""[.!?]+["'”’)\]]*(?=\s|$)"""
)


def is_abbreviation(text: str) -> bool:
    """Check whether text ends with a known abbreviation."""

    normalized = text.rstrip(
        "\"'”’)]"
    ).lower()

    last_word = normalized.split()[-1] if normalized else ""

    if last_word in ABBREVIATIONS:
        return True

    # Preserve dotted initialisms such as U.S. and U.K.

    if re.fullmatch(
        r"(?:[a-z]\.){2,}",
        last_word,
    ):
        return True

    # Preserve single-letter initials such as A. Smith.

    if re.fullmatch(
        r"[a-z]\.",
        last_word,
    ):
        return True

    return False


def split_into_sentences(text: str) -> list[str]:
    """
    Split text into sentences using conservative
    punctuation-based boundary detection.

    Preserve sentence content and retain incomplete
    trailing fragments instead of discarding them.
    """

    text = text.strip()

    if not text:
        return []

    sentences = []
    start = 0

    for match in SENTENCE_BOUNDARY.finditer(text):

        end = match.end()

        candidate = text[start:end].strip()

        if not candidate:
            continue

        punctuation = match.group()

        if (
            punctuation.startswith(".")
            and is_abbreviation(candidate)
        ):
            continue

        sentences.append(candidate)

        start = end

    # Preserve any remaining incomplete sentence.

    remaining = text[start:].strip()

    if remaining:
        sentences.append(remaining)

    return sentences
