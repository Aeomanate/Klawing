"""Batch table rows into independently validated cell translations."""
from __future__ import annotations
from .prompt import build_prompt
from .provider import LlamaCppProvider
from .validation import validate_translation
import sys


def translate_table(payload: dict, config: dict) -> dict:
    settings = config["translation"]
    source_code = str(payload.get("sourceLanguageCode") or "ru")
    target_code = str(payload.get("targetLanguageCode") or "en")
    model = str(payload.get("model") or config["llamaServer"]["model"])
    jobs = payload.get("cells") or []
    rows_per_request = max(1, min(8, int(settings.get("tableRowsPerRequest", 3))))
    provider = LlamaCppProvider(config["llamaServer"])
    translated = []
    elapsed = 0
    prompt_tokens = 0
    output_tokens = 0
    row_groups: dict[int, list[dict]] = {}
    for job in jobs:
        row_groups.setdefault(int(job["rowIndex"]), []).append(job)
    ordered_rows = sorted(row_groups)
    for offset in range(0, len(ordered_rows), rows_per_request):
        selected_rows = ordered_rows[offset:offset + rows_per_request]
        selected = [job for row in selected_rows for job in row_groups[row]]
        sections = []
        all_tokens = []
        for job in selected:
            start = str(job["startToken"])
            end = str(job["endToken"])
            source = str(job["source"])
            tokens = [str(item) for item in job.get("tokens", [])]
            sections.append(f"{start}{source}{end}")
            all_tokens.extend([start, *tokens, end])
        batch_source = "\n".join(sections)
        base_context = str(payload.get("context") or "")
        table_context = (
            f"{base_context}\nTable {payload.get('tableKind') or 'general'}, "
            f"rows {selected_rows[0]}–{selected_rows[-1]}. "
            "Translate only text between the cell boundary tokens. Preserve every boundary token."
        ).strip()
        translate_gemma = "translategemma" in model.lower()
        # TranslateGemma's llama.cpp chat template constructs the translation
        # instruction itself; only the delimited source cells belong in content.
        prompt = batch_source if translate_gemma else build_prompt(batch_source, table_context, source_code, target_code)
        def request_translation(source_text: str, jobs_for_request: list[dict], context_text: str):
            tokens = []
            sections_for_request = []
            for item in jobs_for_request:
                start_token, end_token = str(item["startToken"]), str(item["endToken"])
                sections_for_request.append(f"{start_token}{item['source']}{end_token}")
                tokens.extend([start_token, *[str(value) for value in item.get("tokens", [])], end_token])
            content = "\n".join(sections_for_request)
            prompt_text = content if translate_gemma else build_prompt(content, context_text, source_code, target_code)
            response = provider.translate(
                model, prompt_text, source_code, target_code,
                settings.get("temperature", 0.1), settings.get("maxTokens", 4096),
            )
            validated = validate_translation(
                response["text"], "" if translate_gemma else prompt_text, content, tokens,
                "" if translate_gemma else context_text, source_code, target_code,
            )
            return response, validated

        try:
            result, output = request_translation(batch_source, selected, table_context)
        except ValueError as batch_error:
            # A failed multi-row response must not discard an entire glossary or
            # abbreviation table. Retry each affected row independently.
            if len(selected_rows) <= 1:
                print(
                    f"[translation] table validation failed; model={model!r}, "
                    f"sourceLanguage={source_code}, targetLanguage={target_code}, "
                    f"source={batch_source[:1000]!r}, reason={batch_error}",
                    file=sys.stderr, flush=True,
                )
                raise
            print(
                f"[translation] table batch rejected; retrying {len(selected_rows)} rows individually; "
                f"model={model!r}, reason={batch_error}", file=sys.stderr, flush=True,
            )
            for row_number in selected_rows:
                row_jobs = row_groups[row_number]
                row_source = "\n".join(
                    f"{item['startToken']}{item['source']}{item['endToken']}" for item in row_jobs
                )
                row_context = f"{base_context}\nTable {payload.get('tableKind') or 'general'}, row {row_number}. " \
                    "Translate only text between the cell boundary tokens. Preserve every boundary token.".strip()
                try:
                    row_result, row_output = request_translation(row_source, row_jobs, row_context)
                except ValueError as row_error:
                    print(
                        f"[translation] table row failed; row={row_number}, model={model!r}, "
                        f"source={row_source[:1000]!r}, reason={row_error}",
                        file=sys.stderr, flush=True,
                    )
                    raise
                for job in row_jobs:
                    start_token, end_token = str(job["startToken"]), str(job["endToken"])
                    start = row_output.find(start_token)
                    end = row_output.find(end_token, start + len(start_token))
                    if start < 0 or end < 0:
                        raise ValueError(f"Model damaged cell boundary at row {row_number}, column {job['columnIndex']}.")
                    cell_translation = row_output[start + len(start_token):end].strip()
                    validate_translation(cell_translation, "", str(job["source"]),
                                         [str(item) for item in job.get("tokens", [])], "", source_code, target_code)
                    translated.append({
                        "rowIndex": int(job["rowIndex"]), "columnIndex": int(job["columnIndex"]),
                        "tokenPrefix": str(job["tokenPrefix"]), "source": str(job["source"]),
                        "translation": cell_translation,
                        "lineIndex": int(job.get("lineIndex", 0)), "lineCount": int(job.get("lineCount", 1)),
                        "cellSource": str(job.get("cellSource") or job["source"]),
                    })
                elapsed += int(row_result.get("elapsedMs") or 0)
                prompt_tokens += int(row_result.get("promptTokens") or 0)
                output_tokens += int(row_result.get("outputTokens") or 0)
            continue
        first_start = output.find(str(selected[0]["startToken"]))
        last_end_token = str(selected[-1]["endToken"])
        last_end = output.rfind(last_end_token) + len(last_end_token)
        if first_start != 0 or last_end != len(output):
            raise ValueError("Model added text outside table cell boundaries; this batch was rejected.")
        for job in selected:
            start_token, end_token = str(job["startToken"]), str(job["endToken"])
            start = output.find(start_token)
            end = output.find(end_token, start + len(start_token))
            if start < 0 or end < 0:
                raise ValueError(f"Model damaged cell boundary at row {job['rowIndex']}, column {job['columnIndex']}.")
            cell_translation = output[start + len(start_token):end].strip()
            validate_translation(
                cell_translation, "", str(job["source"]),
                [str(item) for item in job.get("tokens", [])], "",
                source_code, target_code,
            )
            translated.append({
                "rowIndex": int(job["rowIndex"]),
                "columnIndex": int(job["columnIndex"]),
                "tokenPrefix": str(job["tokenPrefix"]),
                "source": str(job["source"]),
                "translation": cell_translation,
                "lineIndex": int(job.get("lineIndex", 0)), "lineCount": int(job.get("lineCount", 1)),
                "cellSource": str(job.get("cellSource") or job["source"]),
            })
        elapsed += int(result.get("elapsedMs") or 0)
        prompt_tokens += int(result.get("promptTokens") or 0)
        output_tokens += int(result.get("outputTokens") or 0)
    return {
        "cells": translated, "model": model, "elapsedMs": elapsed,
        "promptTokens": prompt_tokens or None, "outputTokens": output_tokens or None,
    }
