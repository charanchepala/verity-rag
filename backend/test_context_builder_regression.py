
import unittest

from copy import deepcopy

from app.generation.context_builder import build_context



def create_chunk(
    document_id="document-a",
    chunk_id="chunk-a",
    chunk_index=0,
    page_number=1,
    content="Sample document content."
):
    return {
        "document_id": document_id,
        "chunk_id": chunk_id,
        "chunk_index": chunk_index,
        "page_number": page_number,
        "page_end": page_number,
        "content": content,
    }



class TestContextBuilderRegression(unittest.TestCase):

    # T01
    def test_single_document_labels(self):

        chunks = [
            create_chunk(chunk_id="chunk-1"),
            create_chunk(
                chunk_id="chunk-2",
                chunk_index=1
            ),
        ]

        result = build_context(chunks)

        self.assertEqual(result["source_count"], 2)

        self.assertEqual(
            result["context"].count("Document: D1\n"),
            2
        )

        self.assertNotIn(
            "Document: D2\n",
            result["context"]
        )

    # T02
    def test_multiple_document_labels(self):

        chunks = [
            create_chunk(document_id="document-a"),
            create_chunk(document_id="document-b"),
            create_chunk(document_id="document-c"),
        ]

        result = build_context(chunks)

        for index in range(1, 4):

            self.assertIn(
                f"[Source: S{index}]\n"
                f"Document: D{index}\n",
                result["context"]
            )

        self.assertEqual(result["source_count"], 3)

    # T03
    def test_interleaved_document_chunks(self):

        chunks = [
            create_chunk(
                document_id="document-a",
                chunk_id="chunk-1"
            ),
            create_chunk(
                document_id="document-b",
                chunk_id="chunk-2"
            ),
            create_chunk(
                document_id="document-a",
                chunk_id="chunk-3",
                chunk_index=1
            ),
        ]

        result = build_context(chunks)

        expected = [
            ("S1", "D1"),
            ("S2", "D2"),
            ("S3", "D1"),
        ]

        for source_id, document_label in expected:

            self.assertIn(
                f"[Source: {source_id}]\n"
                f"Document: {document_label}\n",
                result["context"]
            )

    # T04
    def test_retrieval_order_preservation(self):

        chunks = [
            create_chunk(
                chunk_id="chunk-7",
                chunk_index=7,
                page_number=5
            ),
            create_chunk(
                chunk_id="chunk-6",
                chunk_index=6,
                page_number=4
            ),
            create_chunk(
                chunk_id="chunk-2",
                chunk_index=2,
                page_number=2
            ),
        ]

        result = build_context(chunks)

        self.assertEqual(
            [
                source["chunk_index"]
                for source in result["sources"]
            ],
            [7, 6, 2]
        )

        self.assertEqual(
            [
                source["source_id"]
                for source in result["sources"]
            ],
            ["S1", "S2", "S3"]
        )

        self.assertLess(
            result["context"].index("[Source: S1]"),
            result["context"].index("[Source: S2]")
        )

        self.assertLess(
            result["context"].index("[Source: S2]"),
            result["context"].index("[Source: S3]")
        )

    # T05
    def test_cross_page_sentence_continuation(self):

        chunks = [
            create_chunk(
                chunk_id="chunk-7",
                chunk_index=7,
                page_number=5,
                content=(
                    "an authenticated identity "
                    "is allowed to do."
                )
            ),
            create_chunk(
                chunk_id="chunk-6",
                chunk_index=6,
                page_number=4,
                content="Authorization determines what"
            ),
        ]

        result = build_context(chunks)

        self.assertIn(
            "[Source: S1]\n"
            "Document: D1\n"
            "Page: 5\n"
            "Chunk index: 7\n"
            "Content:\n"
            "an authenticated identity is allowed to do.",
            result["context"]
        )

        self.assertIn(
            "[Source: S2]\n"
            "Document: D1\n"
            "Page: 4\n"
            "Chunk index: 6\n"
            "Content:\n"
            "Authorization determines what",
            result["context"]
        )

        self.assertEqual(result["source_count"], 2)

    # T06
    def test_nonconsecutive_chunk_indices(self):

        chunks = [
            create_chunk(
                chunk_id="chunk-3",
                chunk_index=3
            ),
            create_chunk(
                chunk_id="chunk-12",
                chunk_index=12
            ),
        ]

        result = build_context(chunks)

        self.assertIn(
            "Chunk index: 3\n",
            result["context"]
        )

        self.assertIn(
            "Chunk index: 12\n",
            result["context"]
        )

        self.assertEqual(
            [
                source["chunk_index"]
                for source in result["sources"]
            ],
            [3, 12]
        )

    # T07
    def test_empty_chunk_handling(self):

        chunks = [
            create_chunk(
                document_id="empty-document",
                content=""
            ),
            create_chunk(
                document_id="valid-document",
                content="Valid content."
            ),
        ]

        result = build_context(chunks)

        self.assertEqual(result["source_count"], 1)

        self.assertEqual(
            result["sources"][0]["source_id"],
            "S2"
        )

        self.assertIn(
            "[Source: S2]\nDocument: D1\n",
            result["context"]
        )

        self.assertNotIn(
            "[Source: S1]",
            result["context"]
        )

    # T08
    def test_whitespace_only_chunk_handling(self):

        chunks = [
            create_chunk(content=" \n\t "),
            create_chunk(content="Valid content."),
        ]

        result = build_context(chunks)

        self.assertEqual(result["source_count"], 1)

        self.assertEqual(
            result["sources"][0]["source_id"],
            "S2"
        )

        self.assertEqual(
            result["sources"][0]["content"],
            "Valid content."
        )

    # T09
    def test_empty_retrieval_results(self):

        result = build_context([])

        self.assertEqual(
            result,
            {
                "context": "",
                "sources": [],
                "source_count": 0,
            }
        )

    # T10
    def test_all_chunks_empty(self):

        chunks = [
            create_chunk(content=""),
            create_chunk(content="   "),
            create_chunk(content="\n\t"),
        ]

        result = build_context(chunks)

        self.assertEqual(
            result,
            {
                "context": "",
                "sources": [],
                "source_count": 0,
            }
        )

    # T11
    def test_document_label_reset(self):

        first_result = build_context([
            create_chunk(document_id="document-a"),
            create_chunk(document_id="document-b"),
        ])

        second_result = build_context([
            create_chunk(document_id="document-c"),
        ])

        self.assertIn(
            "Document: D2\n",
            first_result["context"]
        )

        self.assertIn(
            "[Source: S1]\nDocument: D1\n",
            second_result["context"]
        )

        self.assertNotIn(
            "Document: D2\n",
            second_result["context"]
        )

    # T12
    def test_source_metadata_preservation(self):

        chunk = create_chunk(
            document_id="document-123",
            chunk_id="chunk-456",
            chunk_index=9,
            page_number=7,
            content="Original source content."
        )

        result = build_context([chunk])

        self.assertEqual(
            result["sources"],
            [
               {
                    "source_id": "S1",
                    "document_id": "document-123",
                    "chunk_id": "chunk-456",
                    "chunk_index": 9,
                    "page_number": 7,
                    "page_end": 7,
                    "content": "Original source content.",
                }
            ]
        )

        self.assertEqual(
            set(result),
            {"context", "sources", "source_count"}
        )

    # T13
    def test_content_preservation(self):

        content = (
            "  First paragraph.\n\n"
            "Second paragraph.\n"
            "• Bullet point.\n  "
        )

        result = build_context([
            create_chunk(content=content)
        ])

        self.assertEqual(
            result["sources"][0]["content"],
            content.strip()
        )

        self.assertTrue(
            result["context"].endswith(
                content.strip()
            )
        )

    # T14
    def test_original_input_remains_unchanged(self):

        chunks = [
            create_chunk(content="  First chunk.  "),
            create_chunk(
                document_id="document-b",
                content="Second chunk."
            ),
        ]

        original = deepcopy(chunks)

        build_context(chunks)

        self.assertEqual(chunks, original)

    # T15
    def test_exact_context_formatting(self):

        chunks = [
            create_chunk(
                chunk_index=6,
                page_number=4,
                content="First source."
            ),
            create_chunk(
                chunk_index=7,
                page_number=5,
                content="Second source."
            ),
        ]

        result = build_context(chunks)

        expected = (
            "[Source: S1]\n"
            "Document: D1\n"
            "Page: 4\n"
            "Chunk index: 6\n"
            "Content:\n"
            "First source.\n\n"
            "[Source: S2]\n"
            "Document: D1\n"
            "Page: 5\n"
            "Chunk index: 7\n"
            "Content:\n"
            "Second source."
        )

        self.assertEqual(
            result["context"],
            expected
        )

    # T16
    def test_document_uuid_exclusion(self):

        document_id = (
            "11111111-2222-4333-8444-555555555555"
        )

        result = build_context([
            create_chunk(document_id=document_id)
        ])

        self.assertNotIn(
            document_id,
            result["context"]
        )

        self.assertEqual(
            result["sources"][0]["document_id"],
            document_id
        )

        self.assertIn(
            "Document: D1\n",
            result["context"]
        )

    # T17
    def test_deterministic_context_construction(self):

        chunks = [
            create_chunk(document_id="document-a"),
            create_chunk(document_id="document-b"),
            create_chunk(
                document_id="document-a",
                chunk_index=1
            ),
        ]

        first_result = build_context(chunks)
        second_result = build_context(chunks)

        self.assertEqual(
            first_result,
            second_result
        )

    # T18
    def test_identical_indices_across_documents(self):

        chunks = [
            create_chunk(
                document_id="document-a",
                chunk_index=0,
                page_number=1
            ),
            create_chunk(
                document_id="document-b",
                chunk_index=0,
                page_number=1
            ),
        ]

        result = build_context(chunks)

        self.assertIn(
            "[Source: S1]\n"
            "Document: D1\n"
            "Page: 1\n"
            "Chunk index: 0\n",
            result["context"]
        )

        self.assertIn(
            "[Source: S2]\n"
            "Document: D2\n"
            "Page: 1\n"
            "Chunk index: 0\n",
            result["context"]
        )

        self.assertEqual(result["source_count"], 2)


if __name__ == "__main__":

    print("=" * 75)
    print("VERITYRAG - CONTEXT BUILDER REGRESSION")
    print("=" * 75)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        TestContextBuilderRegression
    )

    runner = unittest.TextTestRunner(verbosity=2)

    result = runner.run(suite)

    passed = (
        result.testsRun
        - len(result.failures)
        - len(result.errors)
        - len(result.skipped)
    )

    print("\n" + "=" * 75)
    print("REGRESSION SUMMARY")
    print("=" * 75)

    print(f"Tests executed: {result.testsRun}")
    print(f"Tests passed: {passed}/{result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print("External API requests: 0 (local-only tests)")

    successful = (
        result.wasSuccessful()
        and result.testsRun == 18
        and passed == 18
    )

    print(
        "Final result:",
        "PASSED" if successful else "FAILED"
    )

    raise SystemExit(0 if successful else 1)
