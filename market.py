"""Offline market evidence validation and report generation."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def public_url(value):
    if not nonempty(value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme == 'https' and bool(u.hostname) and not u.username and not u.password
    except ValueError:
        return False


def valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value and date.fromisoformat(value) <= date.today()
    except ValueError:
        return False


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ['Dataset must be an object.']
    if data.get('schema_version') != 1 or data.get('kind') != 'market-intelligence':
        errors.append('Invalid schema or kind.')
    if data.get('status') != 'draft' or data.get('approval_required') is not True:
        errors.append('Draft and approval gate required.')
    for key in ('market', 'scope_limitations', 'brand'):
        if not nonempty(data.get(key)):
            errors.append('Missing ' + key)
    evidence = data.get('evidence')
    if not isinstance(evidence, list) or not evidence:
        errors.append('Evidence list required.')
        evidence = []
    ids = set()
    for i, row in enumerate(evidence):
        prefix = f'Evidence {i + 1}: '
        if not isinstance(row, dict):
            errors.append(prefix + 'must be an object.'); continue
        key = row.get('id')
        if not nonempty(key) or key in ids:
            errors.append(prefix + 'unique ID required.')
        else:
            ids.add(key)
        for field in ('company', 'observation', 'limitations'):
            if not nonempty(row.get(field)):
                errors.append(prefix + 'missing ' + field)
        if not public_url(row.get('url')) or not valid_date(row.get('observed_on')):
            errors.append(prefix + 'HTTPS source and valid observation date required.')
        kind = row.get('source_type')
        if kind not in ('website', 'ad_library'):
            errors.append(prefix + 'invalid source type.')
        if kind == 'ad_library':
            for field in ('platform', 'ad_id', 'format'):
                if not nonempty(row.get(field)):
                    errors.append(prefix + 'missing ad field ' + field)
        if row.get('ad_status') != 'not_verified':
            errors.append(prefix + 'ad status must remain not_verified in v0.2.')
    opportunities = data.get('opportunities')
    if not isinstance(opportunities, list) or not opportunities:
        errors.append('Opportunity list required.')
        opportunities = []
    for i, row in enumerate(opportunities):
        prefix = f'Opportunity {i + 1}: '
        if not isinstance(row, dict):
            errors.append(prefix + 'must be an object.'); continue
        if row.get('status') != 'hypothesis':
            errors.append(prefix + 'must be labeled hypothesis.')
        for field in ('idea', 'rationale', 'test', 'metric'):
            if not nonempty(row.get(field)):
                errors.append(prefix + 'missing ' + field)
        refs = row.get('evidence_ids')
        if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or ref not in ids for ref in refs):
            errors.append(prefix + 'valid evidence references required.')
        for field in ('impact', 'confidence', 'effort'):
            value = row.get(field)
            if type(value) is not int or not 1 <= value <= 5:
                errors.append(prefix + field + ' must be an integer from 1 to 5.')
    return errors


def score(row):
    return round(row['impact'] * row['confidence'] / row['effort'], 2)


def report(data):
    errors = validate(data)
    if errors:
        raise ValueError('\n'.join(errors))
    out = ['# Market intelligence: ' + data['brand'], '', '**Draft — owner review required.**', '',
           'Market: ' + data['market'], '', 'Scope: ' + data['scope_limitations'], '', '## Observed evidence', '']
    for row in data['evidence']:
        out += [f"### {row['id']} — {row['company']}", '', row['observation'], '',
                f"Source: {row['url']} ({row['source_type']}; observed {row['observed_on']})",
                'Limitations: ' + row['limitations'], 'Ad status: not verified.', '']
    out += ['## Ranked hypotheses', '', 'Score = impact × confidence / effort (subjective 1–5 inputs; not measured ROI).', '']
    for row in sorted(data['opportunities'], key=lambda r: (-score(r), r['idea'])):
        out += [f"### {row['idea']} — score {score(row):g}", '', row['rationale'],
                'Evidence: ' + ', '.join(row['evidence_ids']), 'Test: ' + row['test'], 'Metric: ' + row['metric'], '']
    return '\n'.join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['validate', 'report'])
    p.add_argument('dataset', type=Path)
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    if args.output and args.command != 'report':
        p.error('--output requires report')
    try:
        data = json.loads(args.dataset.read_text(encoding='utf-8'))
        errors = validate(data)
        if errors:
            raise ValueError('\n'.join(errors))
        result = report(data) if args.command == 'report' else 'PASS: evidence structure; facts require human review.'
        if args.output:
            with args.output.open('x', encoding='utf-8') as f:
                f.write(result + '\n')
        else:
            print(result)
        return 0
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
