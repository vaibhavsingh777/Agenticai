"""Opt-in adapter for the dense structured control."""
from agents.critic.structured import parse, review


def assess(client, model, answer, docs):
    raw = review(client, model, answer, [d.page_content for d in docs], guided=False)
    try:
        result = parse(raw, len(docs))
    except ValueError:
        return {"analyst_verdict": "UNCERTAIN", "analyst_feedback": ""}
    return {"analyst_verdict": result.verdict, "analyst_feedback": result.reason}


def structured_node(state):
    import ollama
    from agents.runtime import TIMEOUT
    from agents.critic.feynman_analyst import llm, vector_store

    answer = state["current_answer"]
    docs = state.get("passages") or vector_store.similarity_search(answer, k=4)
    return assess(ollama.Client(timeout=TIMEOUT), llm.model, answer, docs)
