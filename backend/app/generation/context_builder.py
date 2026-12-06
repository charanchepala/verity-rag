
def build_context(retrieved_chunks: list[dict]) -> dict:
    """
    Convert retrieved chunks into structured context
    and maintain a mapping of source identifiers.

    Include document labels, page ranges, and chunk
    indices to help the generation model understand
    source relationships independently of retrieval ranking.
    """

    context_parts = []
    sources = []
    document_labels = {}

    for index, chunk in enumerate(retrieved_chunks, start=1):

        source_id = f"S{index}"

        content = chunk["content"].strip()

        if not content:
            continue

        document_id = chunk["document_id"]

        if document_id not in document_labels:
            document_labels[document_id] = (
                f"D{len(document_labels) + 1}"
            )

        document_label = document_labels[document_id]

        page_number = chunk["page_number"]
        page_end = chunk.get("page_end")

        if type(page_number) is not int or page_number < 1:
            raise ValueError("Invalid source page number.")

        if page_end is not None:

            if type(page_end) is not int:
                raise ValueError("Invalid source page end.")

            if page_end < page_number:
                raise ValueError("Invalid source page range.")

        if page_end is None:
            page_description = (
                f"Page: {page_number}\n"
                "Page end: Unknown"
            )

        elif page_end == page_number:
            page_description = f"Page: {page_number}"

        else:
            page_description = (
                f"Pages: {page_number}-{page_end}"
            )

        source = {
            "source_id": source_id,
            "document_id": document_id,
            "chunk_id": chunk["chunk_id"],
            "chunk_index": chunk["chunk_index"],
            "page_number": page_number,
            "page_end": page_end,
            "content": content,
        }

        sources.append(source)

        context_parts.append(
            f"[Source: {source_id}]\n"
            f"Document: {document_label}\n"
            f"{page_description}\n"
            f"Chunk index: {chunk['chunk_index']}\n"
            f"Content:\n{content}"
        )

    return {
        "context": "\n\n".join(context_parts),
        "sources": sources,
        "source_count": len(sources),
    }
