"""Priority prediction with documented rules.

Rules are used instead of a model because each result must be explainable,
and there is no labelled priority data to learn from.

    1. Severe incident words (ransomware, data breach...)     -> critical
    2. Many people affected AND work has stopped              -> critical
    3. Many people affected OR work has stopped
       OR the category is Security                            -> high
    4. Routine request (install, new account, how to...)      -> low
    5. Everything else                                        -> medium
"""

import re

SEVERE = r"ransom\w*|data breach|breach|hacked|encrypted|server (?:is )?down|production (?:is )?down|outage"
MANY = r"everyone|entire|whole (?:team|office|department|floor|company)|all (?:users|employees|staff)|multiple users|our (?:team|office|department)"
STOPPED = r"cannot work|can't work|unable to work|work (?:has )?stopped|not turn(?:ing)? on|won't start|urgent\w*|immediately|asap|deadline|(?:is|are) down|blocked|stolen"
ROUTINE = r"request|install|new (?:account|laptop|user|email)|upgrade|how (?:to|do)|would like|please add|when possible|set ?up"


def _find(pattern: str, text: str) -> str | None:
    match = re.search(rf"\b(?:{pattern})\b", text, re.IGNORECASE)
    return match.group(0).lower() if match else None


def predict(text: str, category: str) -> tuple[str, str]:
    """Return the priority and the reason shown to users."""
    if word := _find(SEVERE, text):
        return "critical", f'Severe incident wording: "{word}"'
    many, stopped = _find(MANY, text), _find(STOPPED, text)
    if many and stopped:
        return "critical", f'Many people affected ("{many}") and work is stopped ("{stopped}")'
    if many:
        return "high", f'Many people affected: "{many}"'
    if stopped:
        return "high", f'Work is stopped or urgent: "{stopped}"'
    if category == "Security":
        return "high", "Security issues start at high priority"
    if word := _find(ROUTINE, text):
        return "low", f'Routine request: "{word}"'
    return "medium", "No urgent or routine wording found"
