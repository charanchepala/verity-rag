def precision_at_k(
    retrieved_ids: list[int],
    relevant_ids: list[int],
    k: int
) -> float:
    if k <= 0:
        raise ValueError("k must be greater than zero.")

    if not retrieved_ids:
        return 0.0

    retrieved = retrieved_ids[:k]
    relevant = set(relevant_ids)

    relevant_count = sum(
        1 for chunk_id in retrieved
        if chunk_id in relevant
    )

    return relevant_count / k


def recall_at_k(
    retrieved_ids: list[int],
    relevant_ids: list[int],
    k: int
) -> float:
    if k <= 0:
        raise ValueError("k must be greater than zero.")

    if not relevant_ids:
        return 0.0

    retrieved = set(retrieved_ids[:k])
    relevant = set(relevant_ids)

    relevant_count = len(retrieved & relevant)

    return relevant_count / len(relevant)


def reciprocal_rank(
    retrieved_ids: list[int],
    relevant_ids: list[int]
) -> float:
    relevant = set(relevant_ids)

    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant:
            return 1 / rank

    return 0.0