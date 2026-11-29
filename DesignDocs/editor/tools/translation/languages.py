"""Supported language metadata shared by translation endpoints and document rendering."""
from __future__ import annotations

LANGUAGES = {
    "uk": {"name": "Українська", "englishName": "Ukrainian"},
    "ru": {"name": "Русский", "englishName": "Russian"},
    "en": {"name": "English", "englishName": "English"},
    "de": {"name": "Deutsch", "englishName": "German"},
    "fr": {"name": "Français", "englishName": "French"},
    "es": {"name": "Español", "englishName": "Spanish"},
    "pl": {"name": "Polski", "englishName": "Polish"},
    "it": {"name": "Italiano", "englishName": "Italian"},
    "pt": {"name": "Português", "englishName": "Portuguese"},
    "ja": {"name": "日本語", "englishName": "Japanese"},
    "zh": {"name": "中文", "englishName": "Chinese"},
}


def available_languages(project: dict) -> list[dict]:
    source = str(project.get("sourceLanguage", "en"))
    codes = [source, *project.get("targetLanguages", [])]
    unique = dict.fromkeys(str(code).lower() for code in codes)
    return [
        {"code": code, **LANGUAGES.get(code, {"name": code.upper(), "englishName": code.upper()}),
         "role": "source" if code == source else "translation"}
        for code in unique
    ]


def validate_language_pair(source: str, target: str, project: dict) -> None:
    supported = {item["code"] for item in available_languages(project)}
    if source not in supported or target not in supported:
        raise ValueError(f"Unsupported language pair: {source} → {target}.")
    if source == target:
        raise ValueError("Source and target languages must be different.")
