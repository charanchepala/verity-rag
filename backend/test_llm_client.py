
from app.generation.llm_client import generate_llm_response


print("=" * 65)
print("GROQ LLM CLIENT TEST")
print("=" * 65)

system_prompt = (
    "You are a helpful technical assistant. "
    "Answer clearly and concisely."
)

user_prompt = (
    "What is PostgreSQL? "
    "Explain in two short sentences."
)

result = generate_llm_response(
    system_prompt=system_prompt,
    user_prompt=user_prompt
)

print("\nQUESTION:")
print(user_prompt)

print("\nANSWER:")
print(result["answer"])

print("\nMETADATA:")
print("Provider:", result["provider"])
print("Model:", result["model"])
print("Finish reason:", result["finish_reason"])

print("\nTOKEN USAGE:")
print("Prompt tokens:", result["usage"]["prompt_tokens"])
print("Completion tokens:", result["usage"]["completion_tokens"])
print("Total tokens:", result["usage"]["total_tokens"])

assert result["answer"]
assert result["provider"] == "groq"
assert result["model"]
assert result["finish_reason"] == "stop", "Response may be incomplete."

print("\n" + "=" * 65)
print("LLM client test passed.")
print("=" * 65)
