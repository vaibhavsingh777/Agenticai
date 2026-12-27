"""Process-wide settings shared by the UI and API."""
import os

MODEL = os.getenv("TUTOR_MODEL", "llama3.2").strip()
CRITIC = os.getenv("TUTOR_CRITIC", "original")
TIMEOUT = float(os.getenv("TUTOR_TIMEOUT", "90"))
if not MODEL or CRITIC not in ("original", "structured") or not 0 < TIMEOUT <= 600:
    raise ValueError("Invalid tutor model, critic or timeout setting")


def chat_model(**options):
    from langchain_ollama import ChatOllama
    return ChatOllama(model=MODEL, client_kwargs={"timeout": TIMEOUT}, **options)
