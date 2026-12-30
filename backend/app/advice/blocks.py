"""
The plain-text form of an advisory, as the model writes it and the translator keeps it:

    TITLE: ...
    BODY: ...
    ACTIONS:
    - ...
"""

import re

_LABELS = re.compile(r"^\s*(TITLE|BODY|ACTIONS)\s*:", re.IGNORECASE | re.MULTILINE)


def split(text: str) -> tuple[str, str, list[str]]:
    """The title, the body and the actions. A part that is missing comes back empty."""
    title, body, actions = "", "", []
    part = None
    for line in text.strip().split("\n"):
        line = line.strip()
        label = line.upper()
        if label.startswith("TITLE:"):
            part, title = "title", line[6:].strip()
        elif label.startswith("BODY:"):
            part, body = "body", line[5:].strip()
        elif label.startswith("ACTIONS:"):
            part = "actions"
        elif part == "body" and line and not line.startswith("-"):
            body += " " + line
        elif part == "actions" and line:
            actions.append(line[1:].strip() if line.startswith("-") else line)
    return title, body, actions


def join(title: str, body: str, actions: list[str]) -> str:
    return "\n".join([f"TITLE: {title}", f"BODY: {body}", "ACTIONS:", *(f"- {a}" for a in actions)])


def without_labels(text: str) -> str:
    return _LABELS.sub("", text)
