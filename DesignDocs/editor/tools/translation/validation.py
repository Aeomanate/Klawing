"""Validate translation direction and ensure protected placeholders survive."""
from __future__ import annotations
import re


def _language_text(value: str) -> str:
    """Remove protected translation tokens before detecting the text language."""
    return re.sub(r"⟦DD_[^⟧]+⟧", " ", str(value or ""))


def _letters(value: str) -> list[str]:
    return re.findall(r"[^\W\d_]", _language_text(value), flags=re.UNICODE)


def is_target_language(value: str, source_code: str, target_code: str) -> bool:
    letters = _letters(value)
    if len(letters) < 4:
        return False
    latin = sum(char.isascii() and char.isalpha() for char in letters)
    cyrillic = sum("\u0400" <= char <= "\u04ff" for char in letters)
    if target_code.lower() == "en":
        return latin / len(letters) > 0.75
    if target_code.lower() in {"uk", "ru"} and source_code.lower() == target_code.lower():
        return cyrillic / len(letters) > 0.75
    return False


def validate_tokens(value: str, tokens: list[str]) -> None:
    previous = -1
    for token in tokens:
        first = value.find(token)
        if first < 0 or value.find(token, first + len(token)) >= 0:
            raise ValueError(f"Protected token was changed, removed, or duplicated: {token}")
        if first <= previous:
            raise ValueError(f"Protected token order changed near: {token}")
        previous = first


def validate_translation(output: str, prompt: str, source: str, tokens: list[str],
                         context: str, source_code: str, target_code: str) -> str:
    result = str(output or "").strip()
    if not result:
        raise ValueError("llama.cpp returned an empty translation.")
    normal = re.sub(r"\s+", " ", result).strip()
    prompt_normal = re.sub(r"\s+", " ", prompt).strip()
    source_normal = re.sub(r"\s+", " ", source).strip()
    prompt_markers = re.compile(
        r"Translate only SOURCE TEXT|SOURCE TEXT:|Document context \(|Required terminology:|"
        r"Relevant terminology|Document terminology|Terminology:\s*-|H[1-6]:", re.I,
    )
    if prompt_markers.search(result) and not prompt_markers.search(source):
        raise ValueError("Model returned prompt/context text instead of translating the source.")
    if prompt_normal and prompt_normal in normal:
        raise ValueError("Model echoed the complete translation prompt.")
    context_lines = [re.sub(r"\s+", " ", line).strip() for line in context.splitlines()]
    context_lines = [line for line in context_lines if len(line) >= 8 and line not in source_normal]
    if any(line in normal for line in context_lines):
        raise ValueError("Model copied document context into the translation.")
    validate_tokens(result, tokens)
    source_letters, output_letters = _letters(source), _letters(result)
    source_cyrillic = sum("\u0400" <= char <= "\u04ff" for char in source_letters)
    output_cyrillic = sum("\u0400" <= char <= "\u04ff" for char in output_letters)
    output_latin = sum(char.isascii() and char.isalpha() for char in output_letters)
    if source_cyrillic >= 12 and len(output_letters) >= 20:
        if target_code.lower() == "en" and output_cyrillic / len(output_letters) > 0.22:
            raise ValueError("Model response still contains substantial Cyrillic source text (Russian residue for this direction).")
        if target_code.lower() == "uk":
            russian_only = sum(char in "ыэъёЫЭЪЁ" for char in result)
            if russian_only >= 3:
                raise ValueError("Model response contains Russian-specific letters in a Ukrainian translation.")
    if source_letters and source_normal == normal:
        raise ValueError("Model returned the source unchanged.")
    if is_target_language(source, source_code, target_code):
        raise ValueError("Selected source fragment is already in the target language.")
    if target_code.lower() == "en" and len(output_letters) >= 20 and output_latin / len(output_letters) < 0.65:
        raise ValueError("Model response does not appear to be in English.")
    if target_code.lower() in {"uk", "ru"} and len(output_letters) >= 20 and output_cyrillic / len(output_letters) < 0.65:
        raise ValueError("Model response does not appear to be in the selected Cyrillic language.")
    return result
