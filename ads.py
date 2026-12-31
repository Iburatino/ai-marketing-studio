"""Preview ad-library requests and review competitor ad snapshots locally."""

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import graphed_ads
from market import nonempty, valid_date


PLATFORMS = tuple(graphed_ads.CAPTURE_TOOLS)
PAGE_LIMITATION = 'One library response page. Coverage, current delivery and performance are unverified.'
TEXT_CUES = {
    'offer': re.compile(r'\b(free|discount|save|off|offer|financing)\b', re.I),
    'problem': re.compile(r'\b(tired of|struggling|worried|broken|frustrated|uneven)\b', re.I),
    'proof': re.compile(r'\b(reviews?|rated|certified|licensed|years of experience)\b', re.I),
    'appointment': re.compile(r'\b(schedule|book|appointment|call|consultation|quote|estimate)\b', re.I),
}


def identifier(platform, value, creative=False):
    if type(value) is int:
        value = str(value)
    prefix = 'CR' if creative else 'AR'
    pattern = r'[0-9]{1,32}' if platform == 'meta' else prefix + r'[A-Za-z0-9]{1,64}'
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f'Invalid {platform} {"creative" if creative else "advertiser"} ID.')
    return value


def library_url(platform, advertiser_id, ad_id=None):
    if platform == 'meta':
        query = f'id={ad_id}' if ad_id else f'view_all_page_id={advertiser_id}'
        return f'https://www.facebook.com/ads/library/?{query}'
    url = f'https://adstransparency.google.com/advertiser/{advertiser_id}'
    return f'{url}/creative/{ad_id}' if ad_id else url


def vendor_rows(payload, key):
    rows = payload.get(key) if isinstance(payload, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f'Expected a list of objects in the provider field {key!r}.')
    if payload.get('success') is False or payload.get('error'):
        raise ValueError('The provider reported an error for this ad-library request.')
    return rows


def clean_text(value):
    if not nonempty(value) or value.strip().startswith('{{'):
        return None
    return ' '.join(value.split()) or None


def advertiser_candidates(platform, query, payload):
    list_key, id_key = ('searchResults', 'page_id') if platform == 'meta' else ('advertisers', 'advertiser_id')
    candidates = {}
    for row in vendor_rows(payload, list_key):
        advertiser_id = identifier(platform, row.get(id_key))
        name = clean_text(row.get('name'))
        if not name:
            raise ValueError('Provider advertiser result has no name.')
        candidates.setdefault(advertiser_id, {
            'advertiser_id': advertiser_id, 'name': name,
            'library_url': library_url(platform, advertiser_id),
        })
    return {'platform': platform, 'query': query, 'candidates': list(candidates.values())}


def meta_ad(row):
    snapshot = row.get('snapshot')
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    cards = snapshot.get('cards')
    cards = [card for card in cards if isinstance(card, dict)] if isinstance(cards, list) else []
    first_card = cards[0] if cards else {}
    body = snapshot.get('body')
    if isinstance(body, dict):
        body = body.get('text')
    display_format = (clean_text(snapshot.get('display_format')) or '').lower()
    if len(cards) > 1:
        display_format = 'carousel'
    elif not display_format or display_format in ('dco', 'dpa'):
        if snapshot.get('videos') or first_card.get('video_sd_url') or first_card.get('video_hd_url'):
            display_format = 'video'
        elif snapshot.get('images') or first_card.get('original_image_url'):
            display_format = 'image'
        else:
            display_format = 'unknown'
    return {
        'ad_id': identifier('meta', row.get('ad_archive_id'), creative=True),
        'format': display_format,
        'headline': clean_text(snapshot.get('title')) or clean_text(first_card.get('title')),
        'body': clean_text(body) or clean_text(first_card.get('body')),
        'cta': clean_text(snapshot.get('cta_text')) or clean_text(first_card.get('cta_text')),
    }


def google_ad(row):
    return {
        'ad_id': identifier('google', row.get('creativeId'), creative=True),
        'format': (clean_text(row.get('format')) or 'unknown').lower(),
        'headline': clean_text(row.get('headline')),
        'body': clean_text(row.get('description')),
        'cta': clean_text(row.get('callToAction')),
    }


def snapshot(platform, advertiser_id, competitor, country, observed_on, payload, receipt=None):
    if not valid_date(observed_on):
        raise ValueError('Observation date must be an ISO date that is not in the future.')
    list_key, normalize = ('results', meta_ad) if platform == 'meta' else ('ads', google_ad)
    ads = {}
    for raw_ad in vendor_rows(payload, list_key):
        ad = normalize(raw_ad)
        ads.setdefault(ad['ad_id'], {**ad, 'url': library_url(platform, advertiser_id, ad['ad_id'])})
    return {
        'kind': 'ad-snapshot', 'schema_version': 1, 'status': 'draft', 'approval_required': True,
        'platform': platform, 'advertiser_id': advertiser_id, 'competitor': competitor,
        'country': country, 'observed_on': observed_on,
        'collection': 'graphed-cli' if receipt is not None else 'local-import',
        'graphed_receipt': receipt, 'provider_has_more': bool(payload.get('cursor')),
        'scope_limitations': PAGE_LIMITATION, 'ads': list(ads.values()),
    }


def capture_scope(platform, advertiser_id, country):
    advertiser_id = identifier(platform, advertiser_id)
    if platform == 'meta':
        if not isinstance(country, str) or not re.fullmatch(r'[A-Z]{2}', country):
            raise ValueError('Meta captures require a two-letter uppercase country code.')
        return {'pageId': advertiser_id, 'country': country, 'status': 'ALL', 'trim': False}
    if country is not None:
        raise ValueError('This Google library request does not support a country filter.')
    return {'advertiser_id': advertiser_id}


def validate_snapshot(data):
    if (not isinstance(data, dict) or data.get('kind') != 'ad-snapshot'
            or type(data.get('schema_version')) is not int or data['schema_version'] != 1
            or data.get('status') != 'draft' or data.get('approval_required') is not True):
        raise ValueError('Expected a version 1 ad snapshot draft with an approval gate.')
    platform = data.get('platform')
    if platform not in PLATFORMS or not valid_date(data.get('observed_on')) or not nonempty(data.get('competitor')):
        raise ValueError('Snapshot requires a supported platform, observation date and competitor.')
    advertiser_id = data.get('advertiser_id')
    if not isinstance(advertiser_id, str):
        raise ValueError('Snapshot requires a string advertiser ID.')
    capture_scope(platform, advertiser_id, data.get('country'))
    if not isinstance(data.get('ads'), list):
        raise ValueError('Snapshot requires an ad list.')
    receipt = data.get('graphed_receipt')
    if receipt is not None and not isinstance(receipt, dict):
        raise ValueError('Snapshot receipt must be an object when present.')
    ids = set()
    for ad in data['ads']:
        if not isinstance(ad, dict) or not isinstance(ad.get('ad_id'), str) or not nonempty(ad.get('format')):
            raise ValueError('Each ad needs an ID and format.')
        ad_id = identifier(platform, ad['ad_id'], creative=True)
        if ad_id in ids or ad.get('url') != library_url(platform, advertiser_id, ad_id):
            raise ValueError('Each ad needs a unique ID and its canonical library URL.')
        if any(ad.get(field) is not None and not nonempty(ad[field]) for field in ('headline', 'body', 'cta')):
            raise ValueError('Ad text must contain visible text or be omitted.')
        ids.add(ad_id)
    return data


def compare(before, after):
    scope = ('platform', 'advertiser_id', 'country')
    if any(before.get(field) != after.get(field) for field in scope):
        raise ValueError('Compare snapshots for the same platform, advertiser and country scope.')
    if before['observed_on'] > after['observed_on']:
        raise ValueError('Pass the earlier snapshot first.')
    before_receipt = before.get('graphed_receipt') or {}
    after_receipt = after.get('graphed_receipt') or {}
    if before_receipt.get('run_id') and before_receipt['run_id'] == after_receipt.get('run_id'):
        raise ValueError('Both snapshots came from the same Graphed run. Compare two distinct samples.')
    previous = {ad['ad_id'] for ad in before['ads']}
    current = {ad['ad_id'] for ad in after['ads']}
    return {
        'status': 'draft', 'approval_required': True,
        'competitor': after['competitor'], **{field: after.get(field) for field in scope},
        'before_observed_on': before['observed_on'], 'after_observed_on': after['observed_on'],
        'newly_observed': sorted(current - previous), 'seen_in_both': sorted(current & previous),
        'not_seen_in_current_sample': sorted(previous - current),
        'limitations': PAGE_LIMITATION + ' IDs absent from a sample may still be in the library.',
    }


def analyze(data):
    formats, ctas, cues = Counter(), Counter(), Counter()
    ads, evidence = [], []
    for ad in data['ads']:
        formats[ad['format']] += 1
        cta = clean_text(ad.get('cta'))
        if cta:
            ctas[cta.casefold()] += 1
        copy = ' '.join(ad[field] for field in ('headline', 'body') if ad.get(field))
        matches = [name for name, pattern in TEXT_CUES.items() if pattern.search(copy)]
        cues.update(matches)
        ad_id = ad['ad_id']
        ads.append({'ad_id': ad_id, 'source': ad['url'], 'format': ad['format'], 'cta': cta,
                    'visible_copy_available': bool(copy), 'text_cues': matches})
        description = f"Observed {ad['format']} listing."
        if cta:
            description += f' Visible CTA reads “{cta}”.'
        if matches:
            description += ' Copy mentions ' + ', '.join(matches) + ' cues.'
        evidence.append({
            'id': f"{data['platform']}-{ad_id}", 'company': data['competitor'], 'url': ad['url'],
            'observed_on': data['observed_on'], 'source_type': 'ad_library',
            'observation': description, 'limitations': PAGE_LIMITATION + ' Review the source before use.',
            'platform': data['platform'], 'ad_id': ad_id, 'format': ad['format'], 'ad_status': 'not_verified',
        })
    return {
        'status': 'draft', 'approval_required': True,
        'competitor': data['competitor'], 'platform': data['platform'], 'observed_on': data['observed_on'],
        'ad_count': len(ads), 'ads_without_visible_copy': sum(not ad['visible_copy_available'] for ad in ads),
        'formats': dict(formats), 'ctas': dict(ctas), 'text_cues': dict(cues), 'ads': ads, 'evidence': evidence,
        'limitations': PAGE_LIMITATION + ' Word matches are prompts for review. Video, images and audio are uninspected.',
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    discover = commands.add_parser('discover', help='Find advertiser IDs by name with Graphed or preview the request')
    discover.add_argument('platform', choices=PLATFORMS)
    discover.add_argument('query')
    capture = commands.add_parser('capture', help='Capture one public ad-library page or import a local response')
    capture.add_argument('platform', choices=PLATFORMS)
    capture.add_argument('advertiser_id')
    capture.add_argument('--competitor', required=True)
    capture.add_argument('--country')
    modes = capture.add_mutually_exclusive_group()
    modes.add_argument('--from-json', type=Path)
    capture.add_argument('--observed-on', help='Source observation date for a local import')
    for command in (discover, capture):
        live = modes if command is capture else command
        live.add_argument('--execute', action='store_true', help='Authorize one live Graphed tool call')
        command.add_argument('--account')
        command.add_argument('--project')
        command.add_argument('--max-estimated-credits')
        command.add_argument('--request-id', help='Use the same ID when retrying the same live request')

    monitor = commands.add_parser('compare', help='Compare the IDs observed in two snapshots')
    monitor.add_argument('before', type=Path)
    monitor.add_argument('after', type=Path)
    analysis = commands.add_parser('analyze', help='Summarize visible ad copy, format and CTA locally')
    analysis.add_argument('snapshot', type=Path)
    for command in (discover, capture, monitor, analysis):
        command.add_argument('--output', type=Path, help='Write a new JSON file instead of printing')
    return parser.parse_args(argv)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def serialize(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


def collect(args):
    today = date.today().isoformat()
    platform = args.platform
    if args.command == 'discover':
        query = args.query.strip()
        if not query or len(query) > 160:
            raise ValueError('Provide a public advertiser name or domain up to 160 characters.')
        tool, body = graphed_ads.DISCOVERY_TOOLS[platform], {'query': query}
    else:
        competitor = args.competitor.strip()
        if not competitor:
            raise ValueError('Provide a competitor name.')
        advertiser_id = identifier(platform, args.advertiser_id)
        tool = graphed_ads.CAPTURE_TOOLS[platform]
        body = capture_scope(platform, advertiser_id, args.country)
        if args.from_json:
            if not valid_date(args.observed_on):
                raise ValueError('Provide the original observation date using --observed-on.')
            return snapshot(platform, advertiser_id, competitor, args.country, args.observed_on, read_json(args.from_json))
        if args.observed_on is not None:
            raise ValueError('--observed-on applies to local imports.')

    if not args.execute:
        return {
            'mode': 'dry-run', 'tool': tool, 'input': body, 'account': args.account, 'project': args.project,
            'planned_paid_calls': 1, 'calls_made': 0, 'credits_spent': '0',
            'pricing': 'A live request checks the current catalog rate against the supplied estimate limit.',
        }
    if not all((args.account, args.max_estimated_credits, args.request_id, args.output)):
        raise ValueError('Live calls require --account, --max-estimated-credits, --request-id and --output.')
    if any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', value)
           for value in (args.account, args.project, args.request_id) if value is not None):
        raise ValueError('Account, project and request ID must be plain identifiers.')

    with args.output.open('x', encoding='utf-8') as output:
        receipt = None
        try:
            payload, receipt = graphed_ads.retrieve(
                tool, body, args.account, args.project, args.max_estimated_credits, args.request_id,
            )
            if args.command == 'discover':
                result = advertiser_candidates(platform, query, payload)
                result.update(observed_on=today, graphed_receipt=receipt)
            else:
                result = snapshot(platform, advertiser_id, competitor, args.country, today, payload, receipt)
            output.write(serialize(result))
            output.flush()
        except (OSError, ValueError) as exc:
            output.close()
            args.output.unlink()
            run_id = receipt.get('run_id') if receipt else None
            if run_id:
                raise ValueError(f'{exc} Graphed run {run_id}. Reuse the same request ID for this request.') from None
            raise
    return None


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.command in ('capture', 'discover'):
            result = collect(args)
        elif args.command == 'analyze':
            result = analyze(validate_snapshot(read_json(args.snapshot)))
        else:
            result = compare(validate_snapshot(read_json(args.before)), validate_snapshot(read_json(args.after)))
        if result is not None:
            if args.output:
                with args.output.open('x', encoding='utf-8') as output:
                    output.write(serialize(result))
            else:
                sys.stdout.write(serialize(result))
        return 0
    except (OSError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
