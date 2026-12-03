
import re


def normalize_citations(answer: str) -> str:
    if not isinstance(answer, str):
        raise TypeError("Answer must be a string.")

    citation_patterns = [
        r"【\s*[sS]\s*(\d+)\s*】",
        r"［\s*[sS]\s*(\d+)\s*］",
        r"\[\s*[sS]\s*(\d+)\s*\]"
    ]

    normalized_answer = answer

    for pattern in citation_patterns:
        normalized_answer = re.sub(
            pattern,
            lambda match: f"[S{match.group(1)}]",
            normalized_answer
        )

    return normalized_answer
