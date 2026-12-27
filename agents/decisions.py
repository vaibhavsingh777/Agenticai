"""Interpret model outputs identically in the tutor and offline evaluation."""


def is_pass(feedback: str) -> bool:
    # A critique beginning with "PASS, but ..." still needs review.
    return feedback.strip().upper() in {"PASS", "PASS."}


def parse_intent(output: str) -> str:
    return "TEACH_ME" if output.strip().upper() == "TEACH_ME" else "EVALUATE_ME"


def requests_teaching(text: str) -> bool:
    """Handle direct teaching commands before classifying ambiguous messages."""
    import re
    return bool(re.match(r"^(?:please\s+)?(?:explain|teach me|walk me through)\b",
                         text.strip(), re.IGNORECASE))
