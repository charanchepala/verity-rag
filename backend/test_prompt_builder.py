from app.generation.prompt_builder import build_prompt


QUESTION = "What is multifactor authentication?"

CONTEXT = """
[Source: S1]
Page: 4
Content:
Multifactor authentication combines independent authentication factors.

[Source: S2]
Page: 2
Content:
Users should enable multifactor authentication where available.
""".strip()


result = build_prompt(
    question=QUESTION,
    context=CONTEXT,
)


print("=" * 75)
print("SYSTEM PROMPT")
print("=" * 75)

print(result["system_prompt"])


print("\n" + "=" * 75)
print("USER PROMPT")
print("=" * 75)

print(result["user_prompt"])


print("\n" + "=" * 75)
print("PROMPT VALIDATION")
print("=" * 75)

assert result["system_prompt"].strip()
assert QUESTION in result["user_prompt"]
assert CONTEXT in result["user_prompt"]
assert "[S1]" in result["system_prompt"]
assert "[Source: S1]" in result["user_prompt"]
assert "[Source: S2]" in result["user_prompt"]
assert "END OF SOURCE CONTEXT" in result["user_prompt"]
assert QUESTION not in result["system_prompt"]
assert CONTEXT not in result["system_prompt"]

print("System prompt validation: PASSED")
print("User prompt validation: PASSED")
print("Source preservation: PASSED")
print("Prompt separation: PASSED")


print("\n" + "=" * 75)
print("EMPTY INPUT VALIDATION")
print("=" * 75)

test_cases = [
    ("Empty question", "", CONTEXT),
    ("Whitespace question", "   ", CONTEXT),
    ("Empty context", QUESTION, ""),
    ("Whitespace context", QUESTION, "   "),
]

for name, question, context in test_cases:

    try:
        build_prompt(
            question=question,
            context=context,
        )

    except ValueError as error:
        print(f"{name}: PASSED | {error}")

    else:
        raise AssertionError(
            f"{name}: Expected ValueError."
        )



print("\n" + "=" * 75)
print("CROSS-SOURCE CITATION CONTRACT VALIDATION")
print("=" * 75)

system_prompt = " ".join(
    result["system_prompt"].split()
)

user_prompt = " ".join(
    result["user_prompt"].split()
)

cross_source_checks = {
    "Combined evidence requirement": (
        "A factual claim may require evidence from multiple "
        "sources to establish its complete meaning."
        in system_prompt
    ),

    "Combined evidence evaluation": (
        "Evaluate the combined evidence before forming "
        "the claim."
        in system_prompt
    ),

    "Multiple-source citation requirement": (
        "cite every contributing source together "
        "using the format [S1][S2]"
        in system_prompt
    ),

    "Missing citation prevention": (
        "Do not omit a necessary supporting source."
        in system_prompt
    ),

    "Irrelevant citation prevention": (
        "Do not include irrelevant or unnecessary citations."
        in system_prompt
    ),

    "Source boundary awareness": (
        "A sentence or explanation may continue across "
        "source boundaries."
        in system_prompt
    ),

    "Document structure awareness": (
        "Use document identity, page numbers, and chunk "
        "indices when available to understand source order."
        in system_prompt
    ),

    "Retrieval order awareness": (
        "Retrieval ranking does not necessarily represent "
        "the original document order."
        in system_prompt
    ),

    "Unrelated fragment protection": (
        "Do not combine unrelated fragments or assume "
        "that missing text supports a claim."
        in system_prompt
    ),

    "Final citation audit": (
        "check that the cited sources collectively support "
        "every material assertion in each factual claim."
        in system_prompt
    ),

    "Insufficient evidence protection": (
        "If the available evidence cannot establish a "
        "required assertion, follow the insufficient-context "
        "response rule."
        in system_prompt
    ),

    "User prompt citation completeness": (
        "Cite all necessary evidence supporting each "
        "factual claim."
        in user_prompt
    ),

    "User prompt combined citations": (
        "When a claim depends on multiple sources, cite "
        "every contributing source together."
        in user_prompt
    ),
}

passed = 0

for name, successful in cross_source_checks.items():

    assert successful, f"{name}: FAILED"

    passed += 1

    print(f"{name}: PASSED")


print(
    f"\nCross-source contract checks: "
    f"{passed}/{len(cross_source_checks)}"
)

print("\nAll prompt builder tests passed.")
