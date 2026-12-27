from agents.decisions import parse_intent, requests_teaching
from agents.runtime import chat_model
from graph.state import TutorState

llm = chat_model(temperature=0, format={"type": "string", "enum": ["TEACH_ME", "EVALUATE_ME"]})

def intent_router_node(state: TutorState):
    """
    AGENT 3: The Front-Door Classifier.
    Responsibility: Route the user to either the Feynman track or the Teaching track.
    """
    user_input = state["current_answer"]
    if state.get("mode") == "check":
        return {"user_intent": "EVALUATE_ME"}
    if state.get("mode") == "teach" or requests_teaching(user_input):
        return {"user_intent": "TEACH_ME"}
    
    prompt = f"""You are an intent classifier for an AI Tutor.
    Classify the requested action. Imperatives like Explain or Teach are requests for teaching.
    The user said: "{user_input}"
    
    If the user is asking a direct question, asking you to explain something, or saying they don't know, output exactly: TEACH_ME
    If the user is stating a fact, explaining a concept themselves, or answering a question, output exactly: EVALUATE_ME
    
    Output nothing else except one of those two words.
    """
    
    response = llm.invoke(prompt)
    raw = response.content.strip()
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    return {"user_intent": parse_intent(raw)}
