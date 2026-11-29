"""Build model prompts from one source fragment and its local document context."""

LANGUAGE_NAMES = {
    "ru": "Russian", "en": "English", "uk": "Ukrainian", "de": "German",
    "fr": "French", "es": "Spanish", "pl": "Polish",
    "it": "Italian", "pt": "Portuguese", "ja": "Japanese", "zh": "Chinese",
}


def build_prompt(source: str, context: str, source_code: str, target_code: str) -> str:
    source_language = LANGUAGE_NAMES.get(source_code.lower(), source_code or "source language")
    target_language = LANGUAGE_NAMES.get(target_code.lower(), target_code or "target language")
    context_block = (
        "\n\nDocument context (reference only; do not translate or reproduce it):\n" + context
        if context else ""
    )
    return (
        f"Translate only SOURCE TEXT from {source_language} into {target_language}. "
        "Preserve technical meaning, numbers, units, formulas, code identifiers, product names, "
        "protected formatting tokens, and list structure. Context is reference-only: never copy "
        "its headings, terminology entries, labels, or explanations. Return every protected token "
        "exactly once and in its original order. Do not add introductions, labels, notes, or explanations. "
        "Return only the translated source content."
        f"{context_block}\n\nSOURCE TEXT:\n{source}"
    )
