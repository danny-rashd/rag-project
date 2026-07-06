_SUMMARIZE_MODEL = "claude-sonnet-5"
_ENTITY_MODEL = "claude-sonnet-5"
_SUMMARIZE_SYSTEM = (
    "You are a concise analyst. Summarise the following content in 3–5 sentences, "
    "focusing on the most important facts, names, and events. Do not add opinions."
)
_ENTITY_SYSTEM = (
    "Extract named entities from the text below. "
    "Reply with a JSON array only — no markdown fences, no extra text. "
    "Each element: {\"entity_type\": \"<TYPE>\", \"value\": \"<value>\", \"confidence\": <0.0-1.0>}. "
    "Valid types: person, object, location, organization, time, action, "
    "interaction, event, emotion, relationship, concept."
)
