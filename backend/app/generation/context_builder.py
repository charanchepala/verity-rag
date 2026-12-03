def build_context(retrieved_chunks: list[dict]) -> dict:
    """
    Convert retrieved chunks into structured context
    and maintain a mapping of source identifiers.
    """

    context_parts = []
    sources = []

    for index, chunk in enumerate(retrieved_chunks, start=1):

        source_id = f"S{index}"

        content = chunk["content"].strip()

        if not content:
            continue

        source = {
            "source_id": source_id,
            "document_id": chunk["document_id"],
            "chunk_id": chunk["chunk_id"],
            "chunk_index": chunk["chunk_index"],
            "page_number": chunk["page_number"],
            "content": content,
        }

        sources.append(source)

        context_parts.append(
            f"[Source: {source_id}]\n"
            f"Page: {chunk['page_number']}\n"
            f"Content:\n{content}"
        )

    return {
        "context": "\n\n".join(context_parts),
        "sources": sources,
        "source_count": len(sources),
    }