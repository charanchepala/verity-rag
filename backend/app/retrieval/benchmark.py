
LEGACY_BENCHMARK_DOCUMENT_ID = (
    "406484ef-5a50-4e7f-996c-857b7a90f9e7"
)

UPGRADED_BENCHMARK_DOCUMENT_ID = (
    "a031449b-1253-4d31-bb03-0c1079c2a583"
)


# Original relevance judgments.
# Preserved for historical regression comparisons.

LEGACY_RELEVANCE_DATASET = {
    "password recovery": [1, 2],
    "PostgreSQL transactions and backups": [3, 4],
    "cloud infrastructure services": [4, 5, 6],
    "multi factor authentication": [6],
    "machine learning embeddings": [8, 9],
}


# Relevance judgments for the upgraded chunking pipeline.

UPGRADED_RELEVANCE_DATASET = {
    "password recovery": [1, 2],
    "PostgreSQL transactions and backups": [3, 4],
    "cloud infrastructure services": [4, 5, 6],
    "multi factor authentication": [2, 6],
    "machine learning embeddings": [9, 11],
}


# Cross-page evidence evaluation.
#
# relevant_indices:
#     Chunks containing relevant evidence.
#
# required_indices:
#     Chunks required together to cover the
#     targeted factual evidence for the question.

CROSS_PAGE_RELEVANCE_DATASET = {
    "What does authorization determine?": {
        "legacy": {
            "relevant_indices": [6, 7],
            "required_indices": [6, 7],
        },
        "upgraded": {
            "relevant_indices": [7],
            "required_indices": [7],
        },
    },

    "What is the difference between authentication and authorization?": {
        "legacy": {
            "relevant_indices": [6, 7],
            "required_indices": [6, 7],
        },
        "upgraded": {
            "relevant_indices": [6, 7],
            "required_indices": [6, 7],
        },
    },

    "What is the training set used for?": {
        "legacy": {
            "relevant_indices": [8, 9],
            "required_indices": [8, 9],
        },
        "upgraded": {
            "relevant_indices": [10],
            "required_indices": [10],
        },
    },

    "What are the purposes of the training, validation and test sets?": {
        "legacy": {
            "relevant_indices": [8, 9],
            "required_indices": [8, 9],
        },
        "upgraded": {
            "relevant_indices": [10, 11],
            "required_indices": [10, 11],
        },
    },
}


# Backward-compatible defaults.
#
# Existing evaluation scripts now target the
# upgraded benchmark without import changes.

BENCHMARK_DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID

RELEVANCE_DATASET = UPGRADED_RELEVANCE_DATASET
