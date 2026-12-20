#!/usr/bin/env python3
"""Serve an Aeo DesignFlow host project and render HTML from Markdown on demand."""
from __future__ import annotations

import argparse
import json
import hashlib
import traceback
import subprocess
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from runtime.configuration import load_config
from translation.provider import LlamaCppProvider
from translation.block import translate_block
from translation.table import translate_table
from translation.languages import available_languages, validate_language_pair
from translation.cache_store import TranslationCacheStore
from reviews.store import save_review_events
from reviews.reading import save_reading_events
from runtime.project_paths import EDITOR_ROOT, resolve_project_root

try:
    ROOT = resolve_project_root()
except FileNotFoundError:
    ROOT = None
DATA = ROOT / 'data' if ROOT else None
PROJECT_FILE = DATA / 'project.json' if DATA else None
BUILD_SCRIPT = EDITOR_ROOT / 'tools' / 'build_docs.py'
BUILD_LOCK = threading.Lock()


def is_client_disconnect(error: OSError) -> bool:
    """Return whether an I/O error is the peer closing its HTTP connection."""
    if isinstance(error, (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)):
        return True
    return (getattr(error, 'winerror', None) in {10053, 10054, 10058}
            or error.errno in {32, 104, 107})


def build_inputs(project: dict) -> list[Path]:
    paths = [
        PROJECT_FILE,
        BUILD_SCRIPT,
        EDITOR_ROOT / 'tools' / 'markdown_source.py',
        EDITOR_ROOT / 'tools' / 'reviews' / 'store.py',
        EDITOR_ROOT / 'tools' / 'reviews' / 'reading.py',
        EDITOR_ROOT / 'tools' / 'translation' / 'languages.py',
        EDITOR_ROOT / 'assets' / 'templates' / 'document-shell.html',
        EDITOR_ROOT / 'assets' / 'js' / 'reading-progress.js',
        EDITOR_ROOT / 'assets' / 'js' / 'review-editor.js',
    ]
    reviews_root = DATA / 'reviews'
    if reviews_root.exists():
        paths.append(reviews_root)
    for item in project.get('documents', []):
        source = (DATA / item['source']).resolve()
        if DATA.resolve() not in source.parents:
            raise ValueError(f"Document source escapes data/: {item['source']}")
        paths.append(source)
        review_root = reviews_root / str(item['id']).upper()
        if review_root.exists():
            paths.append(review_root)
            for category in ('cards', 'messages', 'changes'):
                category_path = review_root / category
                if category_path.exists():
                    paths.append(category_path)
        reading_root = reviews_root / (str(item['id']).upper() + '.reading')
        if reading_root.exists():
            paths.append(reading_root)
            events_path = reading_root / 'events'
            if events_path.exists():
                paths.append(events_path)
    return paths


def build_outputs(project: dict) -> list[Path]:
    paths = []
    for item in project.get('documents', []):
        output = (DATA / item['output']).resolve()
        if DATA.resolve() not in output.parents:
            raise ValueError(f"Generated document escapes data/: {item['output']}")
        paths.append(output)
    return paths


def build_is_stale(project: dict) -> bool:
    inputs = build_inputs(project)
    outputs = build_outputs(project)
    if not outputs or any(not path.exists() for path in inputs):
        raise FileNotFoundError('A Markdown source, project manifest, or document template is missing.')
    if any(not path.is_file() for path in outputs):
        return True
    newest_input = max(path.stat().st_mtime_ns for path in inputs)
    oldest_output = min(path.stat().st_mtime_ns for path in outputs)
    return newest_input > oldest_output


def ensure_built() -> None:
    with BUILD_LOCK:
        project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
        if not build_is_stale(project):
            return
        subprocess.run([sys.executable, str(BUILD_SCRIPT), "--project-root", str(ROOT)], cwd=ROOT, check=True)


class DesignDocsHandler(SimpleHTTPRequestHandler):
    def handle(self):
        """Treat a peer closing its browser connection as normal request teardown."""
        try:
            super().handle()
        except OSError as error:
            # A browser closing or replacing a page can interrupt a large HTML/JSON response.
            if is_client_disconnect(error):
                return
            raise

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _ensure_document(self) -> bool:
        route = urlsplit(self.path).path
        try:
            project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
            document_routes = {'/data/' + str(item['output']).replace('\\', '/') for item in project.get('documents', [])}
            if route in document_routes:
                ensure_built()
            return True
        except Exception as error:  # Keep a useful HTTP error instead of silently serving stale HTML.
            self.send_error(500, f'Document rendering failed: {error}')
            return False

    def _send_json(self, status: int, payload: dict) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(encoded)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == '/api/languages':
            try:
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                self._send_json(200, {'languages': available_languages(project),
                                      'defaultLanguage': project.get('defaultTargetLanguage', project.get('sourceLanguage', 'en'))})
            except Exception as error:
                self._send_json(500, {'error': str(error)})
            return
        if route in {'/api/translation-cache', '/api/translation-cache/touch', '/api/translation-snapshot'}:
            try:
                from urllib.parse import parse_qs
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                query = parse_qs(urlsplit(self.path).query)
                document_id = query.get('documentId', [''])[0]
                language = query.get('language', [''])[0]
                document = next((item for item in project.get('documents', []) if item.get('id') == document_id), None)
                if document is None:
                    raise ValueError('Unknown document ID.')
                store = TranslationCacheStore(ROOT, project.get('translationSettings', {}).get('cacheCapacity', 50000))
                if route == '/api/translation-cache':
                    records = store.get_document(str(project['projectId']), document_id, language)
                    self._send_json(200, {'translations': records})
                else:
                    source_path = (DATA / document['source']).resolve()
                    source_revision = hashlib.sha256(source_path.read_bytes()).hexdigest()
                    snapshot = store.get_snapshot(str(project['projectId']), document_id,
                                                  str(document.get('version', '0.1')), source_revision, language)
                    self._send_json(200, {'snapshot': snapshot})
            except (ValueError, KeyError, TypeError) as error:
                self._send_json(422, {'error': str(error)})
            except Exception as error:
                self._send_json(500, {'error': str(error)})
            return
        if route == '/api/models':
            try:
                config = load_config(ROOT)
                settings = config['llamaServer']
                configured = bool(str(settings.get('executable', '')).strip() and str(settings.get('model', '')).strip())
                if not configured:
                    self._send_json(200, {'models': [], 'configured': False})
                    return
                models = LlamaCppProvider(settings).models()
                self._send_json(200, {'models': models, 'configured': True})
            except Exception as error:
                self._send_json(502, {'error': str(error)})
            return
        if not self._ensure_document():
            return
        super().do_GET()

    def do_POST(self):
        route = urlsplit(self.path).path
        if route not in {'/api/translate', '/api/translate-table', '/api/reviews', '/api/reading-progress', '/api/translation-cache', '/api/translation-cache/touch', '/api/translation-snapshot'}:
            self.send_error(404, 'Unknown API route')
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length <= 0 or length > 8 * 1024 * 1024:
                self._send_json(413, {'error': 'Request body must be between 1 byte and 8 MiB.'})
                return
            payload = json.loads(self.rfile.read(length).decode('utf-8'))
            if not isinstance(payload, dict):
                raise ValueError('Request body must be a JSON object.')
            if route == '/api/reviews':
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                document_id = str(payload.get('documentId', ''))
                document = next((item for item in project.get('documents', []) if item.get('id') == document_id), None)
                if document is None:
                    raise ValueError('Unknown document ID.')
                project_id = str(project['projectId'])
                document_version = str(document['version'])
                if payload.get('projectId') != project_id or payload.get('documentVersion') != document_version:
                    raise ValueError('Review request belongs to another project or document revision.')
                if payload.get('format') != 'designdocs-review-events' or payload.get('schemaVersion') != 1:
                    raise ValueError('Unsupported review-event save format.')
                result = save_review_events(ROOT, payload, project_id, document_id, document_version)
            elif route == '/api/reading-progress':
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                document_id = str(payload.get('documentId', ''))
                document = next((item for item in project.get('documents', []) if item.get('id') == document_id), None)
                if document is None:
                    raise ValueError('Unknown document ID.')
                project_id = str(project['projectId'])
                document_version = str(document['version'])
                if payload.get('format') != 'designdocs-reading-events' or payload.get('schemaVersion') != 1:
                    raise ValueError('Unsupported reading-event save format.')
                result = save_reading_events(ROOT, payload, project_id, document_id, document_version)
            elif route in {'/api/translation-cache', '/api/translation-cache/touch', '/api/translation-snapshot'}:
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                if payload.get('projectId') != project.get('projectId'):
                    raise ValueError('Translation cache belongs to another project.')
                store = TranslationCacheStore(ROOT, project.get('translationSettings', {}).get('cacheCapacity', 50000))
                if route == '/api/translation-cache':
                    record = payload.get('record') or {}
                    if not isinstance(record, dict):
                        raise ValueError('Translation cache record must be a JSON object.')
                    document = next((item for item in project.get('documents', [])
                                     if item.get('id') == record.get('documentId')), None)
                    if document is None:
                        raise ValueError('Translation cache references an unknown document/page ID.')
                    if record.get('sourceLanguageCode') != project.get('sourceLanguage'):
                        raise ValueError('Translation cache source language does not match the project manifest.')
                    validate_language_pair(str(record.get('sourceLanguageCode', '')),
                                           str(record.get('targetLanguageCode', '')), project)
                    result = store.upsert(record)
                elif route == '/api/translation-cache/touch':
                    records = payload.get('records', [])
                    if not isinstance(records, list) or len(records) > 10000:
                        raise ValueError('Translation cache touch records must be an array of at most 10000 items.')
                    for record in records:
                        if not isinstance(record, dict) or record.get('projectId') != project.get('projectId'):
                            raise ValueError('Translation cache touch contains an invalid project record.')
                        document = next((item for item in project.get('documents', [])
                                         if item.get('id') == record.get('documentId')), None)
                        if document is None:
                            raise ValueError('Translation cache touch references an unknown document/page ID.')
                    result = store.touch(records)
                else:
                    document_id = str(payload.get('documentId', ''))
                    document = next((item for item in project.get('documents', []) if item.get('id') == document_id), None)
                    if document is None or str(document.get('version')) != str(payload.get('documentVersion')):
                        raise ValueError('Translation snapshot belongs to an unknown or outdated document revision.')
                    source_path = (DATA / document['source']).resolve()
                    expected_revision = hashlib.sha256(source_path.read_bytes()).hexdigest()
                    if payload.get('sourceRevision') != expected_revision:
                        raise ValueError('Translation snapshot source hash does not match the current Git-managed Markdown file.')
                    result = store.save_snapshot(payload)
            else:
                project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
                source_code = str(payload.get('sourceLanguageCode') or project.get('sourceLanguage', 'en'))
                target_code = str(payload.get('targetLanguageCode') or '')
                validate_language_pair(source_code, target_code, project)
                config = load_config(ROOT)
                result = translate_block(payload, config) if route == '/api/translate' else translate_table(payload, config)
            self._send_json(200, result)
        except (ValueError, KeyError, TypeError) as error:
            if route in {'/api/translate', '/api/translate-table'}:
                print(f'[translation] {route} failed: {type(error).__name__}: {error}', file=sys.stderr, flush=True)
            self._send_json(422, {'error': str(error)})
        except RuntimeError as error:
            if route in {'/api/translate', '/api/translate-table'}:
                print(f'[translation] {route} failed: {type(error).__name__}: {error}', file=sys.stderr, flush=True)
            self._send_json(502, {'error': str(error)})
        except Exception as error:
            if route in {'/api/translate', '/api/translate-table'}:
                print(f'[translation] {route} failed with an unexpected exception:', file=sys.stderr, flush=True)
                traceback.print_exc()
            self._send_json(500, {'error': f'Unexpected translation service error: {error}'})

    def do_HEAD(self):
        if not self._ensure_document():
            return
        super().do_HEAD()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, help='Host documentation project root')
    parser.add_argument('--open-browser', action='store_true', help='Open the local workspace after the server starts')
    args = parser.parse_args()
    global ROOT, DATA, PROJECT_FILE
    ROOT = resolve_project_root(args.project_root)
    DATA = ROOT / 'data'
    PROJECT_FILE = DATA / 'project.json'
    workspace = load_config(ROOT)['workspace']
    host = str(workspace['host'])
    port = int(workspace['port'])
    server = ThreadingHTTPServer((host, port), DesignDocsHandler)
    print(f'Aeo DesignFlow listening on http://{host}:{port}/', flush=True)
    print('Document HTML is rendered from Markdown on the first request and rebuilt when sources change.', flush=True)
    if args.open_browser:
        threading.Timer(0.8, webbrowser.open, args=(f'http://{host}:{port}/',)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopping DesignDocs server.', flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
