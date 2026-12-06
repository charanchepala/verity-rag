from app.ingestion.sentence_splitter import (
    split_into_sentences,
)
from app.ingestion.page_reconstructor import (
    reconstruct_page_segments,
)
import re

import tiktoken


# Chunking configuration
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100

encoding = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Return the actual encoded token count."""

    return len(
        encoding.encode(
            text,
            disallowed_special=(),
        )
    )


def validate_chunk_settings(
    chunk_size: int,
    overlap: int,
) -> None:
    """Validate chunking configuration."""

    if type(chunk_size) is not int:
        raise TypeError("chunk_size must be an integer.")

    if type(overlap) is not int:
        raise TypeError("overlap must be an integer.")

    if chunk_size <= 0:
        raise ValueError(
            "chunk_size must be greater than zero."
        )

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be between zero and chunk_size."
        )


def split_into_paragraphs(text: str) -> list[str]:
    """Split text using blank lines as paragraph boundaries."""

    paragraphs = re.split(
        r"\n\s*\n",
        text.strip(),
    )

    return [
        paragraph.strip()
        for paragraph in paragraphs
        if paragraph.strip()
    ]


def get_overlap_text(
    text: str,
    overlap: int = CHUNK_OVERLAP,
) -> str:
    """Return trailing whole words within the overlap limit."""

    if overlap <= 0:
        return ""

    words = text.split()
    overlap_words = []

    for word in reversed(words):

        candidate = " ".join(
            [word] + overlap_words
        )

        if count_tokens(candidate) > overlap:
            break

        overlap_words.insert(0, word)

    return " ".join(overlap_words)


def fit_overlap(
    previous_text: str,
    new_text: str,
    chunk_size: int,
    overlap: int,
    separator: str = " ",
) -> str:
    """
    Retain as much overlap as possible without exceeding
    the token budget after adding new content.
    """

    overlap_words = get_overlap_text(
        previous_text,
        overlap,
    ).split()

    while overlap_words:

        overlap_text = " ".join(overlap_words)

        candidate = (
            overlap_text
            + separator
            + new_text
        )

        if count_tokens(candidate) <= chunk_size:
            return overlap_text

        overlap_words.pop(0)

    return ""


def split_long_paragraph(
    paragraph: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split oversized paragraphs using exact token accounting.

    Preserve whole words and reduce overlap when necessary.
    """

    validate_chunk_settings(
        chunk_size,
        overlap,
    )

    words = paragraph.split()

    chunks = []
    current_text = ""

    for word in words:

        if count_tokens(word) > chunk_size:

            raise ValueError(
                "A single word exceeds the maximum chunk size."
            )

        candidate = (
            f"{current_text} {word}"
            if current_text
            else word
        )

        if count_tokens(candidate) <= chunk_size:

            current_text = candidate
            continue

        if current_text:

            chunks.append(current_text)

        overlap_text = fit_overlap(
            previous_text=current_text,
            new_text=word,
            chunk_size=chunk_size,
            overlap=overlap,
            separator=" ",
        )

        current_text = (
            f"{overlap_text} {word}"
            if overlap_text
            else word
        )

    if current_text:

        chunks.append(current_text)

    return chunks



def get_sentence_overlap(
    sentences: list[str],
    new_sentence: str,
    chunk_size: int,
    overlap: int,
) -> list[str]:
    """
    Retain complete trailing sentences within both
    the overlap budget and the final chunk budget.
    """

    retained = []

    for sentence in reversed(sentences):

        candidate = [sentence] + retained

        overlap_text = " ".join(candidate)

        if count_tokens(overlap_text) > overlap:
            break

        combined_text = " ".join(
            candidate + [new_sentence]
        )

        if count_tokens(combined_text) > chunk_size:
            break

        retained = candidate

    return retained



def split_paragraph_by_sentences(
    paragraph: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split oversized paragraphs at sentence boundaries.

    Fall back to whole-word splitting only when
    an individual sentence exceeds the token limit.
    """

    validate_chunk_settings(
        chunk_size,
        overlap,
    )

    sentences = split_into_sentences(paragraph)

    chunks = []
    current_sentences = []

    for sentence in sentences:

        # A sentence may itself exceed the token limit.

        if count_tokens(sentence) > chunk_size:

            if current_sentences:

                chunks.append(
                    " ".join(current_sentences)
                )

                current_sentences = []

            chunks.extend(
                split_long_paragraph(
                    paragraph=sentence,
                    chunk_size=chunk_size,
                    overlap=overlap,
                )
            )

            continue

        candidate = " ".join(
            current_sentences + [sentence]
        )

        # Preserve the complete sentence if it fits.

        if count_tokens(candidate) <= chunk_size:

            current_sentences.append(sentence)

            continue

        # Release the previous chunk before adding
        # the next complete sentence.

        if current_sentences:

            chunks.append(
                " ".join(current_sentences)
            )

        retained = get_sentence_overlap(
            sentences=current_sentences,
            new_sentence=sentence,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        current_sentences = retained + [sentence]

    if current_sentences:

        chunks.append(
            " ".join(current_sentences)
        )

    for chunk in chunks:

        if not chunk.strip():

            raise RuntimeError(
                "Sentence chunking produced an empty chunk."
            )

        if count_tokens(chunk) > chunk_size:

            raise RuntimeError(
                "Sentence chunking exceeded the token limit."
            )

    return chunks



def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Construct paragraph-aware chunks using exact token counts.
    """

    validate_chunk_settings(
        chunk_size,
        overlap,
    )

    paragraphs = split_into_paragraphs(text)

    chunks = []
    current_text = ""

    for paragraph in paragraphs:

        # Handle oversized paragraphs independently.

        if count_tokens(paragraph) > chunk_size:

            if current_text:

                chunks.append(current_text)
                current_text = ""

            chunks.extend(
                split_paragraph_by_sentences(
                    paragraph=paragraph,
                    chunk_size=chunk_size,
                    overlap=overlap,
                )
            )

            continue

        # Count the actual combined text, including separators.

        candidate = (
            f"{current_text}\n\n{paragraph}"
            if current_text
            else paragraph
        )

        if count_tokens(candidate) <= chunk_size:

            current_text = candidate
            continue

        if current_text:

            chunks.append(current_text)

        previous_sentences = split_into_sentences(
            current_text
        )

        retained = get_sentence_overlap(
            sentences=previous_sentences,
            new_sentence=paragraph,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        overlap_text = " ".join(retained)

        # Account for the actual paragraph separator.

        while retained and count_tokens(
            f"{overlap_text}\n\n{paragraph}"
        ) > chunk_size:

            retained.pop(0)
            overlap_text = " ".join(retained)

        current_text = (
            f"{overlap_text}\n\n{paragraph}"
            if overlap_text
            else paragraph
        )

    if current_text:

        chunks.append(current_text)

    # Enforce the final chunking invariants.

    for chunk in chunks:

        if not chunk.strip():

            raise RuntimeError(
                "Chunking produced an empty chunk."
            )

        if count_tokens(chunk) > chunk_size:

            raise RuntimeError(
                "Chunking exceeded the configured token limit."
            )

    return chunks



def chunk_pages(
    pages: list[dict],
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[dict]:
    """
    Convert extracted PDF pages into token-limited,
    provenance-aware chunks.

    Reconstruct plausible cross-page sentences before
    applying sentence-aware chunking.
    """

    validate_chunk_settings(
        chunk_size,
        overlap,
    )

    segments = reconstruct_page_segments(pages)

    all_chunks = []
    chunk_index = 0

    for segment in segments:

        page_number = segment["page_number"]
        page_end = segment["page_end"]
        content = segment["content"]

        if not content.strip():
            continue

        segment_chunks = chunk_text(
            text=content,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        for chunk in segment_chunks:

            token_count = count_tokens(chunk)

            if not chunk.strip():

                raise RuntimeError(
                    "Generated chunk is empty."
                )

            if token_count > chunk_size:

                raise RuntimeError(
                    "Generated chunk exceeds token limit."
                )

            all_chunks.append({
                "page_number": page_number,
                "page_end": page_end,
                "chunk_index": chunk_index,
                "content": chunk,
                "token_count": token_count,
            })

            chunk_index += 1

    return all_chunks
