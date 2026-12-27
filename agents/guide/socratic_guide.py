from agents.decisions import is_pass
from agents.runtime import chat_model
from langchain_core.messages import SystemMessage
from graph.state import TutorState

# Independent LLM initialization for this specific agent's persona
llm = chat_model()

def socratic_guide_node(state: TutorState):
    """
    AGENT 2: The Socratic Tutor.
    Responsibility: Interact with the user safely, using feedback from the Analyst.
    """
    feedback = state.get("analyst_feedback", "")
    
    sys_prompt = """You are a Socratic AI Tutor. You NEVER give direct answers. 
    Your goal is to guide the student to the answer using the Feynman technique (forcing them to explain it simply).
    """
    
    # Dynamically inject the Critic's feedback into the Guide's brain
    verdict = state.get("analyst_verdict")
    if verdict == "UNCERTAIN":
        sys_prompt += "\nAsk one neutral clarification question. Do not judge or praise the answer."
    elif verdict == "GAP" or (not verdict and feedback.strip() and not is_pass(feedback)):
        sys_prompt += f"\n\nINTERNAL SYSTEM MEMO - The Gap Analyst reviewed the student's input and provided this critique: {feedback}. \nFormulate a guiding question based on this critique to help the student realize their mistake. Do not mention the Gap Analyst to the user."
    elif verdict == "PASS" or (not verdict and is_pass(feedback)):
        sys_prompt += "\n\nThe student answered perfectly (or is just chatting)! Praise them if they explained a concept, and ask what concept they want to tackle next."
        
    # Combine the system persona with the chat history
    messages = [SystemMessage(content=sys_prompt)] + state["messages"]
    
    response = llm.invoke(messages)
    return {"messages": [response]}