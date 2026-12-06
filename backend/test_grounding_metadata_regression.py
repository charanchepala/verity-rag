
import json
import unittest
from copy import deepcopy

from app.generation.grounding_prompt_builder import (
    GROUNDING_SYSTEM_PROMPT,
    build_grounding_prompt,
)


def create_source(
    source_id="S1",
    document_id="document-A",
    page_number=4,
    chunk_index=6,
    content="Authorization determines what",
):
    return {
        "source_id": source_id,
        "document_id": document_id,
        "chunk_id": f"chunk-{source_id}",
        "page_number": page_number,
        "chunk_index": chunk_index,
        "content": content,
    }


def create_claim(claim_id="C1", evidence=None):
    return {
        "claim_id": claim_id,
        "claim_text": (
            "Authorization determines what an "
            "authenticated identity can do."
        ),
        "is_heading": False,
        "evidence": evidence if evidence is not None else [],
    }


def get_payload(claims):
    result = build_grounding_prompt(claims)

    prompt = result["user_prompt"]

    start_marker = "CLAIM DATA:\n\n"
    end_marker = "\n\nEND OF CLAIM DATA"

    start = prompt.index(start_marker) + len(start_marker)
    end = prompt.rindex(end_marker)

    return json.loads(prompt[start:end])


class TestGroundingMetadata(unittest.TestCase):

    def test_exact_evidence_schema(self):
        payload = get_payload([
            create_claim(evidence=[create_source()])
        ])

        self.assertEqual(
            payload[0]["evidence"][0],
            {
                "source_id": "S1",
                "document_label": "D1",
                "page_number": 4,
                "page_end": None,
                "chunk_index": 6,
                "content": "Authorization determines what",
            },
        )

    def test_same_document_label(self):
        payload = get_payload([
            create_claim(evidence=[
                create_source("S1"),
                create_source("S2", page_number=5, chunk_index=7),
            ])
        ])

        self.assertEqual(
            [
                item["document_label"]
                for item in payload[0]["evidence"]
            ],
            ["D1", "D1"],
        )

    def test_different_document_labels(self):
        payload = get_payload([
            create_claim(evidence=[
                create_source("S1", "document-A"),
                create_source("S2", "document-B"),
            ])
        ])

        self.assertEqual(
            [
                item["document_label"]
                for item in payload[0]["evidence"]
            ],
            ["D1", "D2"],
        )

    def test_labels_consistent_across_claims(self):
        payload = get_payload([
            create_claim("C1", [
                create_source("S1", "document-A"),
            ]),
            create_claim("C2", [
                create_source("S2", "document-B"),
                create_source("S3", "document-A"),
            ]),
        ])

        self.assertEqual(
            payload[0]["evidence"][0]["document_label"],
            "D1",
        )

        self.assertEqual(
            [
                item["document_label"]
                for item in payload[1]["evidence"]
            ],
            ["D2", "D1"],
        )

    def test_reverse_document_order_preserved(self):
        payload = get_payload([
            create_claim(evidence=[
                create_source("S1", page_number=5, chunk_index=7),
                create_source("S2", page_number=4, chunk_index=6),
            ])
        ])

        evidence = payload[0]["evidence"]

        self.assertEqual(
            [item["source_id"] for item in evidence],
            ["S1", "S2"],
        )

        self.assertEqual(
            [item["chunk_index"] for item in evidence],
            [7, 6],
        )

        self.assertEqual(
            [item["page_number"] for item in evidence],
            [5, 4],
        )

    def test_cross_page_fragments_preserved(self):
        payload = get_payload([
            create_claim(evidence=[
                create_source(
                    "S1",
                    page_number=5,
                    chunk_index=7,
                    content=(
                        "an authenticated identity "
                        "is allowed to do."
                    ),
                ),
                create_source(
                    "S2",
                    page_number=4,
                    chunk_index=6,
                    content="Authorization determines what",
                ),
            ])
        ])

        evidence = payload[0]["evidence"]

        self.assertEqual(
            evidence[0]["content"],
            "an authenticated identity is allowed to do.",
        )

        self.assertEqual(
            evidence[1]["content"],
            "Authorization determines what",
        )

        self.assertEqual(
            evidence[0]["document_label"],
            evidence[1]["document_label"],
        )

    def test_missing_metadata(self):
        payload = get_payload([
            create_claim(evidence=[
                {
                    "source_id": "S1",
                    "content": "Example evidence.",
                }
            ])
        ])

        self.assertEqual(
            payload[0]["evidence"][0],
            {
                "source_id": "S1",
                "document_label": None,
                "page_number": None,
                "page_end": None,
                "chunk_index": None,
                "content": "Example evidence.",
            },
        )

    def test_missing_document_does_not_consume_label(self):
        payload = get_payload([
            create_claim(evidence=[
                {
                    "source_id": "S1",
                    "content": "Unknown document.",
                },
                create_source("S2", "document-A"),
            ])
        ])

        evidence = payload[0]["evidence"]

        self.assertIsNone(evidence[0]["document_label"])
        self.assertEqual(evidence[1]["document_label"], "D1")

    def test_zero_chunk_index_preserved(self):
        payload = get_payload([
            create_claim(evidence=[
                create_source(chunk_index=0)
            ])
        ])

        self.assertEqual(
            payload[0]["evidence"][0]["chunk_index"],
            0,
        )

    def test_document_labels_reset_between_calls(self):
        get_payload([
            create_claim(evidence=[
                create_source("S1", "document-A"),
                create_source("S2", "document-B"),
            ])
        ])

        payload = get_payload([
            create_claim(evidence=[
                create_source("S3", "document-C")
            ])
        ])

        self.assertEqual(
            payload[0]["evidence"][0]["document_label"],
            "D1",
        )

    def test_evidence_isolation(self):
        payload = get_payload([
            create_claim("C1", [create_source("S1")]),
            create_claim("C2", [create_source("S2")]),
        ])

        self.assertEqual(
            [item["source_id"] for item in payload[0]["evidence"]],
            ["S1"],
        )

        self.assertEqual(
            [item["source_id"] for item in payload[1]["evidence"]],
            ["S2"],
        )

    def test_empty_evidence(self):
        payload = get_payload([create_claim()])

        self.assertEqual(payload[0]["evidence"], [])

    def test_database_identifiers_excluded(self):
        payload = get_payload([
            create_claim(evidence=[create_source()])
        ])

        evidence = payload[0]["evidence"][0]

        self.assertNotIn("document_id", evidence)
        self.assertNotIn("chunk_id", evidence)

    def test_input_immutability(self):
        claims = [
            create_claim(evidence=[create_source()])
        ]

        original = deepcopy(claims)

        build_grounding_prompt(claims)

        self.assertEqual(claims, original)

    def test_deterministic_payload(self):
        claims = [
            create_claim(evidence=[
                create_source("S1"),
                create_source("S2", "document-B"),
            ])
        ]

        self.assertEqual(
            get_payload(claims),
            get_payload(claims),
        )

    def test_structural_metadata_instruction(self):
        prompt = " ".join(GROUNDING_SYSTEM_PROMPT.split())

        self.assertIn(
            "document labels, page numbers, "
            "page-end numbers, and chunk indices",
            prompt,
        )

        self.assertIn(
            "The page_number field identifies "
            "the first contributing page.",
            prompt,
        )

        self.assertIn(
            "The page_end field identifies "
            "the last contributing page.",
            prompt,
        )

        self.assertIn(
            "Missing page-end metadata must be "
            "treated as unknown.",
            prompt,
        )

        self.assertIn(
            "A cross-page range does not by itself "
            "establish that a claim is supported",
            prompt,
        )

    def test_incomplete_evidence_instruction(self):
        prompt = " ".join(GROUNDING_SYSTEM_PROMPT.split())

        self.assertIn(
            "Do not complete missing text using outside "
            "knowledge, assumptions, or familiar definitions.",
            prompt,
        )

    def test_missing_continuation_instruction(self):
        prompt = " ".join(GROUNDING_SYSTEM_PROMPT.split())

        self.assertIn(
            "If the necessary continuation is absent, "
            "do not classify that assertion as supported.",
            prompt,
        )

    def test_adjacency_not_proof_instruction(self):
        prompt = " ".join(GROUNDING_SYSTEM_PROMPT.split())

        self.assertIn(
            "Adjacent chunk indices alone do not establish "
            "semantic continuity.",
            prompt,
        )

    def test_metadata_not_factual_proof_instruction(self):
        prompt = " ".join(GROUNDING_SYSTEM_PROMPT.split())

        self.assertIn(
            "structural information, not factual proof.",
            prompt,
        )

    def test_no_accidental_terminal_commands(self):
        forbidden_fragments = [
            "python -X utf8",
            "python -m py_compile",
            "$LASTEXITCODE",
            "Get-Content app",
            "git diff",
            "git status",
            "Select-String",
            "code -r",
        ]

        for fragment in forbidden_fragments:
            with self.subTest(fragment=fragment):
                self.assertNotIn(
                    fragment,
                    GROUNDING_SYSTEM_PROMPT,
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
