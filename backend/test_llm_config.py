from app.core.config import settings


print("=" * 60)
print("LLM CONFIGURATION VERIFICATION")
print("=" * 60)

api_key_configured = (
    settings.GROQ_API_KEY is not None
    and bool(settings.GROQ_API_KEY.get_secret_value().strip())
    and settings.GROQ_API_KEY.get_secret_value()
    != "your_actual_groq_api_key"
    and settings.GROQ_API_KEY.get_secret_value()
    != "your_groq_api_key"
)

print("Database configured:", bool(settings.DATABASE_URL))
print("LLM provider:", settings.LLM_PROVIDER)
print("Groq API key configured:", api_key_configured)
print("Groq model:", settings.GROQ_MODEL)
print("Maximum tokens:", settings.LLM_MAX_TOKENS)
print("Timeout:", settings.LLM_TIMEOUT, "seconds")

assert settings.LLM_PROVIDER == "groq"
assert api_key_configured, "Groq API key is missing or is a placeholder."
assert settings.GROQ_MODEL
assert settings.LLM_MAX_TOKENS > 0
assert settings.LLM_TIMEOUT > 0

print("=" * 60)
print("All LLM configuration checks passed.")