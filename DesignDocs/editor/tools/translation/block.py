"""Translate and validate one rendered document block."""
from __future__ import annotations
from .prompt import build_prompt
from .provider import LlamaCppProvider
from .validation import validate_translation
import sys


def _uses_translate_gemma(model: str) -> bool:
    return "translategemma" in model.lower()


def translate_block(payload: dict, config: dict) -> dict:
    settings = config["translation"]
    source_code = str(payload.get("sourceLanguageCode") or "ru")
    target_code = str(payload.get("targetLanguageCode") or "en")
    source = str(payload.get("source") or "")
    context = str(payload.get("context") or "")
    tokens = [str(item) for item in payload.get("tokens", [])]
    model = str(payload.get("model") or config["llamaServer"]["model"])
    translate_gemma = _uses_translate_gemma(model)
    # llama.cpp applies TranslateGemma's dedicated chat template from the
    # language-code kwargs. Its message content must be source text only.
    # A generic prose prompt is interpreted as text to translate and can make
    # the model echo instructions/context instead of translating the block.
    prompt = source if translate_gemma else build_prompt(source, context, source_code, target_code)
    result = LlamaCppProvider(config["llamaServer"]).translate(
        model, prompt, source_code, target_code,
        settings.get("temperature", 0.1), settings.get("maxTokens", 4096),
    )
    try:
        result["text"] = validate_translation(
            result["text"], "" if translate_gemma else prompt, source, tokens,
            "" if translate_gemma else context, source_code, target_code,
        )
    except ValueError as error:
        print(
            f"[translation] validation failed; model={model!r}, "
            f"sourceLanguage={source_code}, targetLanguage={target_code}, "
            f"source={source[:500]!r}, rawModelOutput={result['text'][:2000]!r}, "
            f"reason={error}",
            file=sys.stderr, flush=True,
        )
        raise
    return result
