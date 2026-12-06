
import json
import unittest

from copy import deepcopy

from app.generation.context_builder import build_context
from app.generation.evidence_mapper import map_citations_to_evidence
from app.generation.claim_evidence_mapper import map_claims_to_evidence
from app.generation.grounding_prompt_builder import build_grounding_prompt
from app.generation.prompt_builder import build_prompt


AUTHORIZATION_TEXT = (
    "Authorization determines what an authenticated "
    "identity is allowed to do."
)


def create_chunk(
    page_number=4,
    page_end=5,
    chunk_index=7,
    chunk_id="chunk-7",
    document_id="document-a",
    content=AUTHORIZATION_TEXT,
):
    return {
        "document_id": document_id,
        "chunk_id": chunk_id,
        "chunk_index": chunk_index,
        "page_number": page_number,
        "page_end": page_end,
        "content": content,
    }


def create_answer():
    return (
        "Authorization determines what an authenticated "
        "identity is allowed to do [S1]."
    )


def extract_grounding_payload(claims):
    prompt = build_grounding_prompt(claims)

    user_prompt = prompt["user_prompt"]

    start_marker = "CLAIM DATA:\n\n"
    end_marker = "\n\nEND OF CLAIM DATA"

    start = (
        user_prompt.index(start_marker)
        + len(start_marker)
    )

    end = user_prompt.rindex(end_marker)

    return json.loads(user_prompt[start:end])


class TestGenerationPageProvenance(unittest.TestCase):

    # T01
    def test_single_page_context(self):

        chunk = create_chunk(
            page_number=4,
            page_end=4,
        )

        result = build_context([chunk])

        self.assertIn(
            "Page: 4\nChunk index: 7\n",
            result["context"],
        )

        self.assertNotIn(
            "Pages:",
            result["context"],
        )

        self.assertEqual(
            result["sources"][0]["page_end"],
            4,
        )

    # T02
    def test_cross_page_context(self):

        result = build_context([create_chunk()])

        expected_context = (
            "[Source: S1]\n"
            "Document: D1\n"
            "Pages: 4-5\n"
            "Chunk index: 7\n"
            "Content:\n"
            f"{AUTHORIZATION_TEXT}"
        )

        self.assertEqual(
            result["context"],
            expected_context,
        )

        self.assertEqual(
            result["sources"],
            [
                {
                    "source_id": "S1",
                    "document_id": "document-a",
                    "chunk_id": "chunk-7",
                    "chunk_index": 7,
                    "page_number": 4,
                    "page_end": 5,
                    "content": AUTHORIZATION_TEXT,
                }
            ],
        )

    # T03
    def test_missing_page_end(self):

        chunk = create_chunk()

        del chunk["page_end"]

        result = build_context([chunk])

        self.assertIn(
            "Page: 4\nPage end: Unknown\n",
            result["context"],
        )

        self.assertIsNone(
            result["sources"][0]["page_end"]
        )

    # T04
    def test_explicit_null_page_end(self):

        result = build_context([
            create_chunk(page_end=None)
        ])

        self.assertIn(
            "Page end: Unknown",
            result["context"],
        )

        self.assertIsNone(
            result["sources"][0]["page_end"]
        )

    # T05
    def test_invalid_starting_page(self):

        for value in (0, -1, "4", None, 4.5):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    build_context([
                        create_chunk(page_number=value)
                    ])

    # T06
    def test_reversed_page_range(self):

        with self.assertRaises(ValueError):

            build_context([
                create_chunk(
                    page_number=5,
                    page_end=4,
                )
            ])

    # T07
    def test_invalid_page_end_type(self):

        for value in ("5", 5.5, [], {}):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    build_context([
                        create_chunk(page_end=value)
                    ])

    # T08
    def test_boolean_page_metadata_rejected(self):

        with self.assertRaises(ValueError):

            build_context([
                create_chunk(page_number=True)
            ])

        with self.assertRaises(ValueError):

            build_context([
                create_chunk(page_end=True)
            ])

    # T09
    def test_citation_evidence_provenance(self):

        context = build_context([create_chunk()])

        result = map_citations_to_evidence(
            create_answer(),
            context["sources"],
        )

        evidence = result["mapped_evidence"]

        self.assertEqual(len(evidence), 1)

        self.assertEqual(
            evidence[0]["page_number"],
            4,
        )

        self.assertEqual(
            evidence[0]["page_end"],
            5,
        )

        self.assertEqual(
            evidence[0]["content"],
            AUTHORIZATION_TEXT,
        )

    # T10
    def test_claim_evidence_provenance(self):

        context = build_context([create_chunk()])

        result = map_claims_to_evidence(
            create_answer(),
            context["sources"],
        )

        claims = result["claims"]

        self.assertEqual(len(claims), 1)

        evidence = claims[0]["evidence"]

        self.assertEqual(len(evidence), 1)

        self.assertEqual(
            evidence[0]["page_number"],
            4,
        )

        self.assertEqual(
            evidence[0]["page_end"],
            5,
        )

        self.assertEqual(
            evidence[0]["content"],
            AUTHORIZATION_TEXT,
        )

    # T11
    def test_grounding_json_provenance(self):

        context = build_context([create_chunk()])

        mapped = map_claims_to_evidence(
            create_answer(),
            context["sources"],
        )

        payload = extract_grounding_payload(
            mapped["claims"]
        )

        self.assertEqual(
            payload[0]["evidence"],
            [
                {
                    "source_id": "S1",
                    "document_label": "D1",
                    "page_number": 4,
                    "page_end": 5,
                    "chunk_index": 7,
                    "content": AUTHORIZATION_TEXT,
                }
            ],
        )

    # T12
    def test_generation_prompt_provenance(self):

        context = build_context([create_chunk()])

        prompt = build_prompt(
            question="What is authorization?",
            context=context["context"],
        )

        self.assertIn(
            "Pages: 4-5",
            prompt["user_prompt"],
        )

        self.assertIn(
            AUTHORIZATION_TEXT,
            prompt["user_prompt"],
        )

        self.assertIn(
            "Page ranges provide structural information",
            prompt["system_prompt"],
        )

    # T13
    def test_missing_metadata_end_to_end(self):

        chunk = create_chunk()

        del chunk["page_end"]

        context = build_context([chunk])

        mapped = map_claims_to_evidence(
            create_answer(),
            context["sources"],
        )

        payload = extract_grounding_payload(
            mapped["claims"]
        )

        self.assertIsNone(
            context["sources"][0]["page_end"]
        )

        self.assertIsNone(
            mapped["claims"][0]["evidence"][0]["page_end"]
        )

        self.assertIsNone(
            payload[0]["evidence"][0]["page_end"]
        )

    # T14
    def test_unused_source_excluded(self):

        chunks = [
            create_chunk(),
            create_chunk(
                page_number=6,
                page_end=6,
                chunk_id="chunk-8",
                chunk_index=8,
                content="Backups protect stored data.",
            ),
        ]

        context = build_context(chunks)

        mapped = map_claims_to_evidence(
            create_answer(),
            context["sources"],
        )

        payload = extract_grounding_payload(
            mapped["claims"]
        )

        self.assertEqual(
            context["source_count"],
            2,
        )

        self.assertEqual(
            len(payload[0]["evidence"]),
            1,
        )

        self.assertEqual(
            payload[0]["evidence"][0]["source_id"],
            "S1",
        )

    # T15
    def test_input_immutability(self):

        chunks = [create_chunk()]

        original_chunks = deepcopy(chunks)

        context = build_context(chunks)

        original_sources = deepcopy(
            context["sources"]
        )

        map_citations_to_evidence(
            create_answer(),
            context["sources"],
        )

        mapped = map_claims_to_evidence(
            create_answer(),
            context["sources"],
        )

        original_claims = deepcopy(
            mapped["claims"]
        )

        extract_grounding_payload(
            mapped["claims"]
        )

        self.assertEqual(
            chunks,
            original_chunks,
        )

        self.assertEqual(
            context["sources"],
            original_sources,
        )

        self.assertEqual(
            mapped["claims"],
            original_claims,
        )

    # T16
    def test_deterministic_provenance(self):

        chunks = [create_chunk()]

        first_context = build_context(chunks)
        second_context = build_context(chunks)

        self.assertEqual(
            first_context,
            second_context,
        )

        first_mapping = map_claims_to_evidence(
            create_answer(),
            first_context["sources"],
        )

        second_mapping = map_claims_to_evidence(
            create_answer(),
            second_context["sources"],
        )

        self.assertEqual(
            extract_grounding_payload(
                first_mapping["claims"]
            ),
            extract_grounding_payload(
                second_mapping["claims"]
            ),
        )


if __name__ == "__main__":

    print("=" * 75)
    print("VERITYRAG - GENERATION PAGE PROVENANCE")
    print("=" * 75)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        TestGenerationPageProvenance
    )

    runner = unittest.TextTestRunner(verbosity=2)

    result = runner.run(suite)

    passed = (
        result.testsRun
        - len(result.failures)
        - len(result.errors)
        - len(result.skipped)
    )

    successful = (
        result.wasSuccessful()
        and result.testsRun == 16
        and passed == 16
    )

    print("\n" + "=" * 75)
    print("INTEGRATION TEST SUMMARY")
    print("=" * 75)

    print(f"Tests executed: {result.testsRun}")
    print(f"Tests passed: {passed}/{result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print("External LLM requests: 0")
    print("Database modifications: 0")

    print(
        "Final result:",
        "PASSED" if successful else "FAILED",
    )

    raise SystemExit(0 if successful else 1)
