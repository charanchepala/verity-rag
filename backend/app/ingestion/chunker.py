
import re
import tiktoken


# Chunking configuration
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100

encoding = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Return the number of tokens in a text."""
    return len(encoding.encode(text))


def split_into_paragraphs(text: str) -> list[str]:
    """Split text using blank lines as paragraph boundaries."""

    paragraphs = re.split(r"\n\s*\n", text.strip())

    return [
        paragraph.strip()
        for paragraph in paragraphs
        if paragraph.strip()
    ]

def get_overlap_text(text: str, overlap: int = CHUNK_OVERLAP) -> str:
    """
    Return the last whole words of text within the overlap token limit.
    """

    words = text.split()
    overlap_words = []

    for word in reversed(words):
        candidate = " ".join([word] + overlap_words)

        if count_tokens(candidate) > overlap:
            break

        overlap_words.insert(0, word)

    return " ".join(overlap_words)


def split_long_paragraph(
        paragraph: str,
        chunk_size: int = CHUNK_SIZE,
        overlap: int = CHUNK_OVERLAP
    ) -> list[str]:
        """Split a long paragraph while preserving whole words."""

        words = paragraph.split()
        chunks = []
        current_words = []
        current_tokens = 0

        for word in words:
            word_tokens = count_tokens(word)

            if word_tokens > chunk_size:
                raise ValueError(
                    "A single word exceeds the maximum chunk size."
                )

            if current_tokens + word_tokens > chunk_size:
                chunks.append(" ".join(current_words))

                # Retain whole words from the previous chunk
                # until we reach the approximate overlap size.
                overlap_words = []
                overlap_tokens = 0

                for previous_word in reversed(current_words):
                    previous_tokens = count_tokens(previous_word)

                    if overlap_tokens + previous_tokens > overlap:
                        break

                    overlap_words.insert(0, previous_word)
                    overlap_tokens += previous_tokens

                current_words = overlap_words
                current_tokens = overlap_tokens

            current_words.append(word)
            current_tokens += word_tokens

        if current_words:
            chunks.append(" ".join(current_words))

        return chunks



def chunk_text(text: str, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size.")

    paragraphs = split_into_paragraphs(text)

    chunks = []
    current_paragraphs = []
    current_tokens = 0

    for paragraph in paragraphs:
        paragraph_tokens = count_tokens(paragraph)

        # Handle paragraphs larger than the chunk limit.
        if paragraph_tokens > chunk_size:

            if current_paragraphs:
                current_text = "\n\n".join(current_paragraphs)
                chunks.append(current_text)

                current_paragraphs = []
                current_tokens = 0

            chunks.extend(
                split_long_paragraph(
                    paragraph,
                    chunk_size,
                    overlap
                )
            )
            continue

        # Check whether the paragraph fits in the current chunk.
        if current_tokens + paragraph_tokens > chunk_size:

            current_text = "\n\n".join(current_paragraphs)
            chunks.append(current_text)

            # Carry the ending of the previous chunk forward.
            overlap_text = get_overlap_text(current_text, overlap)
            overlap_tokens = count_tokens(overlap_text)

            current_paragraphs = (
                [overlap_text] if overlap_text else []
            )
            current_tokens = overlap_tokens

            # If overlap leaves insufficient room, start fresh.
            if current_tokens + paragraph_tokens > chunk_size:
                current_paragraphs = []
                current_tokens = 0

        current_paragraphs.append(paragraph)
        current_tokens += paragraph_tokens

    # Add the final chunk.
    if current_paragraphs:
        chunks.append("\n\n".join(current_paragraphs))

    return chunks



def chunk_pages(
    pages: list[dict],
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP
) -> list[dict]:

    all_chunks = []
    chunk_index = 0

    for page in pages:

        page_number = page["page_number"]
        text = page["text"]

        if not text.strip():
            continue

        page_chunks = chunk_text(
            text,
            chunk_size,
            overlap
        )

        for chunk in page_chunks:

            all_chunks.append({
                "page_number": page_number,
                "chunk_index": chunk_index,
                "content": chunk,
                "token_count": count_tokens(chunk)
            })

            chunk_index += 1

    return all_chunks
