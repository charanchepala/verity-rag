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


print("\nAll prompt builder tests passed.")