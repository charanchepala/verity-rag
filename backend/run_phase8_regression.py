
import os
import re
import subprocess
import sys

from pathlib import Path
from time import perf_counter


BACKEND_DIR = Path(__file__).resolve().parent




REGRESSION_SUITES = [
    ("test_citation_extraction.py", 20),
    ("test_citation_normalizer.py", 10),
    ("test_citation_presence.py", 25),
    ("test_source_id_validation.py", 15),
    ("test_citation_validation.py", 25),
    ("test_evidence_mapper.py", 28),
    ("test_claim_extractor.py", 40),
    ("test_claim_extractor_regression.py", 30),
    ("test_claim_evidence_mapper.py", 41),
    ("test_grounding_prompt_builder.py", 59),
    ("test_grounding_response_parser.py", 101),
    ("test_grounding_verifier.py", 78),
    ("test_deterministic_grounding.py", 83),
    ("test_hybrid_grounding_verifier.py", 60),
    ("test_verification_decision.py", 85),
    ("test_verification_service.py", 71),
    ("test_verified_rag_pipeline.py", 67),
    ("test_pipeline_release_guard.py", 57),
    ("test_context_builder_regression.py", 18),
    ("test_chunk_token_accounting.py", 20),
    ("test_sentence_splitter.py", 20),
    ("test_sentence_aware_chunking.py", 18),
    ("test_page_reconstructor.py", 22),
    ("test_cross_page_chunking.py", 18),
    ("test_generation_page_provenance.py", 16),
    ("test_grounding_metadata_regression.py", 21),
    ("test_grounding_evaluation_preflight.py", 20),
]


SUITE_TIMEOUT_SECONDS = 180
EXPECTED_SUITE_COUNT = 27
EXPECTED_CASE_COUNT = 1068




def extract_test_counts(output: str) -> tuple[int, int]:
    matches = re.findall(
        r"Tests passed:\s*(\d+)\s*/\s*(\d+)",
        output,
        flags=re.IGNORECASE,
    )
    if matches:
        passed, total = matches[-1]
        return int(passed), int(total)

    normalization_matches = re.findall(
        r"All\s+(\d+)\s+citation normalization tests passed\.",
        output,
        flags=re.IGNORECASE,
    )
    if normalization_matches:
        total = int(normalization_matches[-1])
        return total, total

    preflight_matches = re.findall(
        r"Validated cases:\s*(\d+)\s*/\s*(\d+)",
        output,
        flags=re.IGNORECASE,
    )

    if preflight_matches:

        passed, total = map(
            int,
            preflight_matches[-1],
        )

        if not re.search(
            r"^Prepared batches:\s*5/5\s*$",
            output,
            flags=re.MULTILINE,
        ):
            raise ValueError(
                "Grounding preflight batch validation failed."
            )

        if not re.search(
            r"^Preflight result:\s*PASSED\s*$",
            output,
            flags=re.MULTILINE,
        ):
            raise ValueError(
                "Grounding preflight did not pass."
            )

        return passed, total

    unittest_matches = re.findall(
        r"^Ran\s+(\d+)\s+tests?\s+in\s+[\d.]+s\s*$",
        output,
        flags=re.MULTILINE,
    )

    if unittest_matches:

        if not re.search(
            r"^OK\s*$",
            output,
            flags=re.MULTILINE,
        ):
            raise ValueError(
                "Unittest did not report a clean pass."
            )

        total = int(unittest_matches[-1])

        return total, total

    raise ValueError("Test result summary was not found.")


def validate_configuration() -> None:

    if sys.flags.optimize != 0:
        raise RuntimeError(
            "Optimized Python execution is not permitted."
        )

    filenames = [
        filename
        for filename, _ in REGRESSION_SUITES
    ]

    if len(filenames) != len(set(filenames)):
        raise ValueError(
            "Duplicate regression suites detected."
        )

    if any(
        type(count) is not int or count <= 0
        for _, count in REGRESSION_SUITES
    ):
        raise ValueError(
            "Invalid expected regression test count."
        )

    if len(REGRESSION_SUITES) != EXPECTED_SUITE_COUNT:
        raise ValueError(
            "Unexpected regression suite count."
        )

    if sum(
        count for _, count in REGRESSION_SUITES
    ) != EXPECTED_CASE_COUNT:
        raise ValueError(
            "Unexpected total regression case count."
        )


def run_regression() -> int:

    validate_configuration()

    child_env = os.environ.copy()
    child_env.pop("PYTHONOPTIMIZE", None)

    start_time = perf_counter()

    expected_total = sum(
        count
        for _, count in REGRESSION_SUITES
    )

    results = []

    print("=" * 90)
    print("VERITYRAG - PHASE 8 CONSOLIDATED REGRESSION")
    print("=" * 90)

    print("Python executable:", sys.executable)
    print("Backend directory:", BACKEND_DIR)
    print("Total suites:", len(REGRESSION_SUITES))
    print("Expected test cases:", expected_total)

    missing_files = [
        filename
        for filename, _ in REGRESSION_SUITES
        if not (BACKEND_DIR / filename).is_file()
    ]

    if missing_files:

        print("\nMissing regression files:")

        for filename in missing_files:
            print("-", filename)

        return 1

    for index, (filename, expected_count) in enumerate(
        REGRESSION_SUITES,
        start=1
    ):

        print("\n" + "-" * 90)

        print(
            f"[{index}/{len(REGRESSION_SUITES)}] "
            f"{filename}"
        )

        print("Expected tests:", expected_count)

        suite_start = perf_counter()

        try:

            process = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    str(BACKEND_DIR / filename)
                ],
                cwd=BACKEND_DIR,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=child_env,
                timeout=SUITE_TIMEOUT_SECONDS,
            )

        except subprocess.TimeoutExpired:

            print("Result: FAILED")
            print(
                "Suite exceeded timeout:",
                SUITE_TIMEOUT_SECONDS,
                "seconds",
            )
            print("Regression execution stopped.")

            return 1

        elapsed = round(
            perf_counter() - suite_start,
            4
        )

        output = (
            process.stdout
            + "\n"
            + process.stderr
        )

        if process.returncode != 0:

            print(output)

            print("Result: FAILED")
            print("Exit code:", process.returncode)
            print("Regression execution stopped.")

            return 1

        try:

            passed, total = extract_test_counts(
                output
            )

        except ValueError as error:

            print(output)
            print("Result: FAILED")
            print("Reason:", error)

            return 1

        if (
            passed != total
            or total != expected_count
        ):

            print(output)

            print("Result: FAILED")
            print("Expected:", expected_count)
            print("Actual passed:", passed)
            print("Actual total:", total)

            return 1

        api_counts = re.findall(
            (
                r"^\s*(?:Actual\s+)?"
                r"(?:External API|External LLM|LLM API|"
                r"Generation API|Grounding API)"
                r"\s+requests:\s*(\d+)"
            ),
            output,
            flags=re.IGNORECASE | re.MULTILINE
        )

        if any(
            int(count) != 0
            for count in api_counts
        ):

            print(output)
            print("Result: FAILED")
            print("Unexpected external API usage.")

            return 1

        failure_counts = re.findall(
            r"^\s*(?:Failures|Errors|Skipped):\s*(\d+)",
            output,
            flags=re.IGNORECASE | re.MULTILINE,
        )

        if any(
            int(count) != 0
            for count in failure_counts
        ):

            print(output)
            print("Result: FAILED")
            print(
                "Reported failures, errors, or skipped tests."
            )

            return 1

        results.append({
            "filename": filename,
            "passed": passed,
            "total": total,
            "elapsed": elapsed
        })

        print(f"Tests passed: {passed}/{total}")
        print(f"Execution time: {elapsed:.4f}s")
        print("Result: PASSED")

    total_passed = sum(
        result["passed"]
        for result in results
    )

    total_executed = sum(
        result["total"]
        for result in results
    )

    total_elapsed = round(
        perf_counter() - start_time,
        4
    )

    print("\n" + "=" * 90)
    print("CONSOLIDATED REGRESSION SUMMARY")
    print("=" * 90)

    print(
        f"{'Test suite':<45}"
        f"{'Passed':>8}"
        f"{'Total':>8}"
        f"{'Time (s)':>12}"
    )

    print("-" * 90)

    for result in results:

        print(
            f"{result['filename']:<45}"
            f"{result['passed']:>8}"
            f"{result['total']:>8}"
            f"{result['elapsed']:>12.4f}"
        )

    print("-" * 90)

    print(
        f"Suites passed: "
        f"{len(results)}/{len(REGRESSION_SUITES)}"
    )

    print(
        f"Tests passed: "
        f"{total_passed}/{total_executed}"
    )

    print("Expected test cases:", expected_total)
    print("Total execution time:", total_elapsed, "s")

    if (
        total_passed != expected_total
        or total_executed != expected_total
    ):

        print("Final result: FAILED")

        return 1

    print("Final result: PASSED")
    print("All Phase 8 regression suites passed.")
    print("=" * 90)

    return 0


if __name__ == "__main__":

    sys.exit(run_regression())
