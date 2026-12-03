import re


SYNONYMS = {
    r"\bmulti[\s-]+factor\b": "multifactor",
}


def normalize_query(query: str) -> str:
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    normalized = query.strip().lower()

    for pattern, replacement in SYNONYMS.items():
        normalized = re.sub(
            pattern,
            replacement,
            normalized
        )

    return normalized