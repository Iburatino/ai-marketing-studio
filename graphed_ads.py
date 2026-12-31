"""Opt-in transport for the Graphed CLI's public ad-library tools."""

import hashlib
import json
import re
import subprocess
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory


DISCOVERY_TOOLS = {
    'meta': 'scrapecreators:v1/facebook/adLibrary/search/companies',
    'google': 'scrapecreators:v1/google/adLibrary/advertisers/search',
}
CAPTURE_TOOLS = {
    'meta': 'scrapecreators:v1/facebook/adLibrary/company/ads',
    'google': 'scrapecreators:v1/google/company/ads',
}
RUN_ID = re.compile(r'trn_[A-Za-z0-9_-]{1,100}')
FIXED_PRICE = re.compile(r'(\d+(?:\.\d+)?)\s+credits?\s*/\s*(?:call|search|request)', re.I)


def credit_amount(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError('Expected a finite, non-negative credit amount.') from None
    if not amount.is_finite() or amount < 0:
        raise ValueError('Expected a finite, non-negative credit amount.')
    return amount


def catalog_price(catalog, tool):
    entries = catalog.get('tools') if isinstance(catalog, dict) else None
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict) or entry.get('id') != tool:
                continue
            pricing = entry.get('pricing')
            if isinstance(pricing, dict):
                item_price = pricing.get('perItemCredits')
                if item_price is not None and (type(item_price) not in (int, float) or item_price != 0):
                    break
                if pricing.get('unit') in ('call', 'search', 'request'):
                    return credit_amount(pricing.get('baseCredits'))
                break
            cost = entry.get('cost')
            if tool == CAPTURE_TOOLS['google'] and isinstance(cost, str):
                cost = cost.removesuffix(' (25 with ad details)')
            match = FIXED_PRICE.fullmatch(cost.strip()) if isinstance(cost, str) else None
            if match:
                return credit_amount(match[1])
            break
    raise ValueError('Graphed did not quote a fixed per-call rate for the requested tool.')


def invoke(arguments, timeout, body=None):
    try:
        result = subprocess.run(
            ['graphed', '--format', 'json', 'tools', *arguments],
            input=body if body is not None else '',
            capture_output=True, text=True, timeout=timeout, check=False,
        )
    except FileNotFoundError:
        raise ValueError('Graphed CLI is unavailable. Install and authenticate it separately for live use.') from None
    except subprocess.TimeoutExpired:
        raise ValueError('Graphed CLI timed out. The server may still be processing the request.') from None
    if result.returncode:
        raise ValueError('Graphed CLI failed. Check the CLI version, login and account scope.')
    return result.stdout


def json_response(content):
    try:
        return json.loads(content)
    except (ValueError, UnicodeError):
        raise ValueError('Graphed did not return a readable JSON response.') from None


def retrieve(tool, body, account, project, max_estimated_credits, request_id):
    if tool not in (*DISCOVERY_TOOLS.values(), *CAPTURE_TOOLS.values()):
        raise ValueError('Unsupported Graphed ad-library tool.')
    cap = credit_amount(max_estimated_credits)
    if not account or not request_id:
        raise ValueError('Live calls require an explicit account and request ID.')
    price = catalog_price(json_response(invoke(['catalog', 'detail', tool], 30)), tool)
    if price > cap:
        raise ValueError(f'Graphed quoted {price} credits, above your estimate limit of {cap}.')

    scope = ['--account', account]
    if project:
        scope.extend(['--project', project])
    request = json.dumps([account, project, tool, body, request_id], sort_keys=True)
    key = 'studio-ads-' + hashlib.sha256(request.encode('utf-8')).hexdigest()

    with TemporaryDirectory(prefix='studio-graphed-') as directory:
        result_path = Path(directory) / 'result.json'
        run_id_path = Path(directory) / 'run-id.txt'
        run_id = None
        try:
            invoke([
                'run', tool, *scope, '--wait', '--timeout', '120',
                '--body', '-', '--idempotency-key', key,
                '--out', str(result_path), '--run-id-file', str(run_id_path),
            ], timeout=135, body=json.dumps(body))
            payload = json_response(result_path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            run_id = read_run_id(run_id_path)
            detail = f' Graphed run {run_id}.' if run_id else ''
            raise ValueError(f'{exc}{detail} Reuse the same request ID for this request.') from None
        run_id = read_run_id(run_id_path)

    billed = None
    if run_id:
        try:
            receipt = json_response(invoke(['get', run_id, *scope], 30))
            if isinstance(receipt, dict) and receipt.get('id') == run_id:
                value = receipt.get('billedCredits')
                if value is not None:
                    billed = credit_amount(value)
        except ValueError:
            pass  # A failed billing lookup must not discard a successful ad capture.
    return payload, {
        'run_id': run_id, 'estimate_limit_credits': str(cap), 'estimated_credits': str(price),
        'billed_credits': None if billed is None else str(billed),
        'billing_exceeded_estimate_limit': None if billed is None else billed > cap,
    }


def read_run_id(path):
    try:
        value = path.read_text(encoding='utf-8').strip()
    except (OSError, UnicodeError):
        return None
    return value if RUN_ID.fullmatch(value) else None
