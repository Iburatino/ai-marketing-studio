"""Local step-by-step control panel for the studio.

Serves web/index.html and a small JSON API that calls the existing studio,
market and ads functions in-process. Binds to 127.0.0.1 only, makes no
outbound requests, and every save passes the same validators as the CLI.
"""
import argparse
import json
import sys
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import ads
import market
import studio

ROOT = studio.ROOT
WEB_PAGE = ROOT / 'web' / 'index.html'
READ_DIRS = ('work', 'examples')
MAX_BODY = 5 * 1024 * 1024
LOCAL_HOSTS = ('127.0.0.1', 'localhost', '[::1]')


class ApiError(ValueError):
    def __init__(self, message, status=HTTPStatus.BAD_REQUEST):
        super().__init__(message)
        self.status = status


def work_dir():
    return studio.ROOT / 'work'


def file_kind(data):
    return data.get('kind') if isinstance(data, dict) else None


def validate_any(data):
    """Route a JSON document to the validator that owns its kind."""
    kind = file_kind(data)
    if kind == 'market-intelligence':
        return {'kind': kind, 'validator': 'market', 'errors': market.validate(data)}
    if kind == 'ad-snapshot':
        try:
            ads.validate_snapshot(data)
            errors = []
        except ValueError as exc:
            errors = [str(exc)]
        return {'kind': kind, 'validator': 'ads', 'errors': errors}
    return {'kind': kind, 'validator': 'studio', 'errors': studio.validate(data)}


def resolve_read_path(rel):
    if not isinstance(rel, str) or not rel:
        raise ApiError('A file path is required.')
    candidate = Path(rel)
    if candidate.is_absolute() or candidate.suffix != '.json' or any(part in ('..', '') for part in candidate.parts):
        raise ApiError('Only .json files inside work/ or examples/ can be opened.')
    if candidate.parts[0] not in READ_DIRS or len(candidate.parts) != 2:
        raise ApiError('Only .json files inside work/ or examples/ can be opened.')
    base = work_dir() if candidate.parts[0] == 'work' else studio.ROOT / 'examples'
    path = base / candidate.name
    if not path.is_file():
        raise ApiError(f'{rel} does not exist.', HTTPStatus.NOT_FOUND)
    return path


def list_files():
    rows = []
    for folder in READ_DIRS:
        base = work_dir() if folder == 'work' else studio.ROOT / 'examples'
        if not base.is_dir():
            continue
        for path in sorted(base.glob('*.json')):
            entry = {'path': f'{folder}/{path.name}', 'name': path.stem, 'folder': folder,
                     'modified': datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec='seconds'),
                     'kind': None, 'status': None, 'valid': None}
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                entry['kind'] = file_kind(data)
                entry['status'] = data.get('status') if isinstance(data, dict) else None
                entry['valid'] = not validate_any(data)['errors']
            except (ValueError, OSError):
                entry['kind'] = 'invalid-json'
            rows.append(entry)
    return rows


def load_input(body):
    """Accept either an inline document or a path to one."""
    if isinstance(body.get('data'), dict):
        return body['data'], body.get('path')
    if 'path' in body:
        path = resolve_read_path(body['path'])
        return studio.load(path), body['path']
    raise ApiError('Provide data or a path.')


def require_text(body, key):
    value = body.get(key)
    if not studio.has_text(value):
        raise ApiError(f'{key} is required.')
    return value.strip()


def status_payload():
    skills = sorted(p.parent.name for p in (studio.ROOT / '.agents/skills').glob('*/SKILL.md'))
    return {
        'python': sys.version.split()[0], 'skills': skills, 'profiles': studio.profile_names(),
        'formats': list(studio.FORMATS), 'handoff_tools': list(studio.HANDOFF_TOOLS),
        'check_statuses': list(studio.CHECK_STATUSES), 'review_checks': [{'id': i, 'label': l} for i, l in studio.REVIEW_CHECKS],
        'ad_platforms': list(ads.PLATFORMS), 'integrations': 'none active; no outbound requests from this server',
    }


def save_document(body):
    name = require_text(body, 'name')
    if not studio.re.fullmatch(studio.NAME_PATTERN, name):
        raise ApiError('Use a 1–80 character name containing only letters, digits, underscores and hyphens.')
    data = body.get('data')
    if not isinstance(data, dict):
        raise ApiError('data must be a JSON object.')
    result = validate_any(data)
    if result['errors']:
        raise ApiError('Fix validation errors before saving: ' + '; '.join(result['errors']))
    target = work_dir() / (name + '.json')
    overwritten = target.exists()
    if overwritten and body.get('overwrite') is not True:
        raise ApiError(f'work/{name}.json already exists. Confirm overwrite to replace it.', HTTPStatus.CONFLICT)
    target.parent.mkdir(exist_ok=True)
    with target.open('w' if overwritten else 'x', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write('\n')
    return {'path': f'work/{name}.json', 'overwritten': overwritten, 'kind': result['kind']}


def handle(method, route, query, body):
    """Dispatch one API call. Returns a JSON-serialisable payload or raises ApiError."""
    if method == 'GET':
        if route == '/api/status':
            return status_payload()
        if route == '/api/profiles':
            return {name: studio.profile(name) for name in studio.profile_names()}
        if route == '/api/files':
            return {'files': list_files()}
        if route == '/api/file':
            rel = (query.get('path') or [None])[0]
            path = resolve_read_path(rel)
            data = studio.load(path)
            return {'path': rel, 'data': data, 'validation': validate_any(data)}
        raise ApiError('Unknown endpoint.', HTTPStatus.NOT_FOUND)
    if method != 'POST':
        raise ApiError('Method not allowed.', HTTPStatus.METHOD_NOT_ALLOWED)
    if not isinstance(body, dict):
        raise ApiError('Request body must be a JSON object.')
    if route == '/api/validate':
        data = body.get('data')
        if not isinstance(data, (dict, list)):
            raise ApiError('data is required.')
        return validate_any(data)
    if route == '/api/campaign':
        data = studio.campaign(require_text(body, 'goal'), require_text(body, 'audience'), body.get('brand') or 'mint-air')
        return {'data': data, 'validation': validate_any(data)}
    if route == '/api/video':
        duration = body.get('duration')
        if type(duration) is not int:
            raise ApiError('duration must be a whole number of seconds.')
        data = studio.video(require_text(body, 'concept'), duration, body.get('format') or '9:16', body.get('style') or 'night-drive')
        return {'data': data, 'validation': validate_any(data)}
    if route == '/api/review':
        brief, path = load_input(body)
        data = studio.review(brief, path or 'inline brief')
        return {'data': data, 'validation': validate_any(data)}
    if route == '/api/handoff':
        brief, _ = load_input(body)
        data = studio.handoff(brief, body.get('tool'))
        return {'data': data, 'validation': validate_any(data)}
    if route == '/api/market-report':
        data, _ = load_input(body)
        return {'markdown': market.report(data)}
    if route == '/api/ads/import':
        platform = body.get('platform')
        if platform not in ads.PLATFORMS:
            raise ApiError('platform must be meta or google.')
        payload = body.get('payload')
        if not isinstance(payload, dict):
            raise ApiError('payload must be the provider response object.')
        country = body.get('country') or None
        advertiser_id = ads.identifier(platform, body.get('advertiser_id'))
        ads.capture_scope(platform, advertiser_id, country)
        data = ads.snapshot(platform, advertiser_id, require_text(body, 'competitor'), country, body.get('observed_on'), payload)
        return {'data': data, 'validation': validate_any(data)}
    if route == '/api/ads/analyze':
        data, _ = load_input(body)
        return {'analysis': ads.analyze(ads.validate_snapshot(data))}
    if route == '/api/ads/compare':
        before, after = body.get('before'), body.get('after')
        if not isinstance(before, dict) or not isinstance(after, dict):
            raise ApiError('before and after snapshots are required.')
        return {'comparison': ads.compare(ads.validate_snapshot(before), ads.validate_snapshot(after))}
    if route == '/api/save':
        return save_document(body)
    raise ApiError('Unknown endpoint.', HTTPStatus.NOT_FOUND)


class Handler(BaseHTTPRequestHandler):
    server_version = 'StudioPanel/0.5'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        if self.server.verbose:
            super().log_message(fmt, *args)

    def send_json(self, status, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(raw)

    def local_request(self):
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
        if host not in LOCAL_HOSTS:
            return False
        origin = self.headers.get('Origin')
        if origin:
            origin_host = urlsplit(origin).hostname or ''
            if origin_host not in ('127.0.0.1', 'localhost', '::1'):
                return False
        site = self.headers.get('Sec-Fetch-Site')
        return site in (None, 'same-origin', 'none')

    def do_GET(self):
        if not self.local_request():
            return self.send_json(HTTPStatus.FORBIDDEN, {'error': 'Local browser requests only.'})
        parts = urlsplit(self.path)
        if parts.path in ('/', '/index.html'):
            try:
                raw = WEB_PAGE.read_bytes()
            except OSError:
                return self.send_json(HTTPStatus.NOT_FOUND, {'error': 'web/index.html is missing.'})
            self.send_response(HTTPStatus.OK)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src blob: data:; media-src blob:; connect-src 'self'")
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            return self.wfile.write(raw)
        self.dispatch('GET', parts, None)

    def do_POST(self):
        if not self.local_request():
            return self.send_json(HTTPStatus.FORBIDDEN, {'error': 'Local browser requests only.'})
        parts = urlsplit(self.path)
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            return self.send_json(HTTPStatus.BAD_REQUEST, {'error': 'Invalid Content-Length.'})
        if length > MAX_BODY:
            return self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {'error': 'Request body too large.'})
        raw = self.rfile.read(length) if length else b''
        try:
            body = json.loads(raw.decode('utf-8')) if raw else {}
        except ValueError:
            return self.send_json(HTTPStatus.BAD_REQUEST, {'error': 'Request body must be valid JSON.'})
        self.dispatch('POST', parts, body)

    def dispatch(self, method, parts, body):
        try:
            payload = handle(method, parts.path, parse_qs(parts.query), body)
            self.send_json(HTTPStatus.OK, payload)
        except ApiError as exc:
            self.send_json(exc.status, {'error': str(exc)})
        except (ValueError, OSError) as exc:
            self.send_json(HTTPStatus.BAD_REQUEST, {'error': str(exc)})


def make_server(host='127.0.0.1', port=8765, verbose=False):
    if host not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('The control panel only binds to a loopback address.')
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.verbose = verbose
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', help='Open the page in the default browser')
    parser.add_argument('--verbose', action='store_true', help='Log each request')
    args = parser.parse_args(argv)
    if not WEB_PAGE.is_file():
        print('Error: web/index.html is missing.', file=sys.stderr)
        return 1
    try:
        server = make_server(port=args.port, verbose=args.verbose)
    except OSError as exc:
        print(f'Error: cannot bind 127.0.0.1:{args.port} ({exc}).', file=sys.stderr)
        return 1
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    print(f'Studio control panel at {url} (local only; Ctrl+C to stop)')
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
