import argparse, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
NAME_PATTERN = r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}'
FORMATS = ('9:16', '16:9', '1:1')
HANDOFF_TOOLS = ('kling', 'descript')
CHECK_STATUSES = ('PASS', 'FAIL', 'NOT CHECKED', 'N/A')
REVIEW_CHECKS = (
    ('structure', 'Brief structure passes the local validator'),
    ('sources_and_dates', 'Sources and access dates are recorded and verifiable'),
    ('service_claims', 'No unverified service, pricing, credential or performance claims'),
    ('audience_cta_alignment', 'Audience, message and CTA align with the brief goal'),
    ('creative_continuity', 'Creative continuity, footage labels and timeline are consistent'),
    ('rights_privacy', 'Media, music, likeness and data rights are confirmed'),
    ('accessibility', 'Captions, contrast and readability reviewed'),
    ('cost_approval', 'Owner approved scope, cost, uploads and publication'),
)

def profile_names():
    return sorted(p.stem for p in (ROOT / 'profiles').glob('*.json'))

def profile(name):
    if not re.fullmatch(NAME_PATTERN, name) or not (ROOT / 'profiles' / (name + '.json')).is_file():
        raise ValueError(f'Unknown profile {name!r}. Available: {", ".join(profile_names()) or "none"}.')
    return json.loads((ROOT / 'profiles' / (name + '.json')).read_text(encoding='utf-8'))

def save(name, data):
    if not re.fullmatch(NAME_PATTERN, name):
        raise ValueError('Use a 1–80 character name containing only letters, digits, underscores and hyphens.')
    folder = ROOT / 'work'
    folder.mkdir(exist_ok=True)
    path = folder / (name + '.json')
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False); f.write('\n')
    return path

def load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        raise ValueError(f'{path} is not valid JSON: {e}')

def campaign(goal, audience, brand='mint-air'):
    return {'schema_version':1, 'kind':'campaign', 'status':'draft', 'brand':profile(brand), 'goal':goal, 'audience':audience, 'concepts':[{'angle':a,'evidence':[], 'status':'hypothesis'} for a in ['Design before equipment selection','Comfort tailored to the home','Guidance for premium system decisions']], 'cta':'Request a consultation (verify availability)', 'metrics':['qualified inquiries','consultation conversion rate'], 'approval_required':True}

def video(concept, duration, fmt, style='night-drive'):
    if not 3 <= duration <= 600: raise ValueError('Duration must be between 3 and 600 seconds.')
    cuts=[0,round(duration*.2,2),round(duration*.65,2),duration]
    return {'schema_version':1,'kind':'video','status':'draft','concept':concept,'format':fmt,'duration_seconds':duration,'style':profile(style),'shots':[{'start':cuts[i],'end':cuts[i+1],'intent':a,'source':None,'source_in':None,'source_out':None} for i,a in enumerate(['Establish atmosphere; subtle push-in','Hero gesture; selective purple trail and slow motion','Resolve movement; clean ending or CTA'])],'approval_required':True}

def review(brief, subject_path):
    """Build a QA review record. Only the structure check is filled automatically; every other check starts as NOT CHECKED."""
    if not isinstance(brief, dict) or not has_text(brief.get('kind')):
        raise ValueError('Cannot review: the file is not a studio brief with a kind.')
    structure_errors = validate(brief)
    checks = []
    for check_id, label in REVIEW_CHECKS:
        entry = {'id': check_id, 'label': label, 'status': 'NOT CHECKED', 'finding': None}
        if check_id == 'structure':
            entry['status'] = 'FAIL' if structure_errors else 'PASS'
            entry['finding'] = '; '.join(structure_errors) if structure_errors else 'Local validator accepted the brief. Structure only; facts and creative quality still need human review.'
        checks.append(entry)
    return {
        'schema_version': 1, 'kind': 'review', 'status': 'draft',
        'subject': {'path': str(subject_path), 'kind': brief['kind']},
        'checks': checks, 'defects': [], 'revisions': [], 'known_limitations': [],
        'owner_approved': False, 'publication_ready': False, 'approval_required': True,
    }

def handoff(brief, tool):
    """Build a Kling or Descript handoff brief from a valid video brief. It describes requested work; it never records execution."""
    if tool not in HANDOFF_TOOLS:
        raise ValueError(f'Tool must be one of: {", ".join(HANDOFF_TOOLS)}.')
    if not isinstance(brief, dict) or brief.get('kind') != 'video':
        raise ValueError('Handoff briefs are built from video briefs only.')
    errors = validate(brief)
    if errors:
        raise ValueError('Video brief must validate before handoff: ' + '; '.join(errors))
    style = brief.get('style') if isinstance(brief.get('style'), dict) else {}
    items = []
    for index, shot in enumerate(brief['shots'], start=1):
        item = {'shot': index, 'start': shot['start'], 'end': shot['end'],
                'duration_seconds': round(shot['end'] - shot['start'], 2), 'intent': shot['intent']}
        if tool == 'kling':
            item.update({'motion_prompt': shot['intent'], 'reference': shot.get('source'),
                         'continuity': 'Opening frame' if index == 1 else f'Match the closing frame and motion direction of shot {index - 1}',
                         'artifact_watchlist': ['faces', 'hands', 'on-screen text', 'speech sync']})
        else:
            item.update({'clip': shot.get('source'), 'clip_in': shot.get('source_in'), 'clip_out': shot.get('source_out'),
                         'transcript_edits': [], 'captions': 'to confirm', 'review_notes': []})
        items.append(item)
    return {
        'schema_version': 1, 'kind': 'handoff', 'status': 'draft', 'tool': tool, 'executed': False,
        'source_brief': {'concept': brief['concept'], 'format': brief['format'], 'duration_seconds': brief['duration_seconds'],
                         'style': style.get('name')},
        'style_effects': style.get('effects', []), 'style_rules': style.get('rules', []), 'audio': style.get('audio'),
        'items': items, 'sample_first': True,
        'approvals': {'cost': False, 'upload': False, 'scope': None},
        'approval_required': True,
    }

def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_campaign(d):
    errors = []
    for field in ('goal', 'audience', 'cta'):
        if not has_text(d.get(field)):
            errors.append(f'{field} must be non-empty text.')

    brand = d.get('brand')
    if not isinstance(brand, dict) or not has_text(brand.get('name')):
        errors.append('brand must be an object with a non-empty name.')

    concepts = d.get('concepts')
    if not isinstance(concepts, list) or not concepts:
        errors.append('concepts must be a non-empty list.')
        concepts = []
    for index, concept in enumerate(concepts, start=1):
        if not isinstance(concept, dict):
            errors.append(f'Concept {index} must be an object.')
            continue
        if not has_text(concept.get('angle')):
            errors.append(f'Concept {index} needs a non-empty angle.')
        if not isinstance(concept.get('evidence'), list):
            errors.append(f'Concept {index} evidence must be a list.')

    metrics = d.get('metrics')
    if not isinstance(metrics, list) or not metrics or not all(map(has_text, metrics)):
        errors.append('metrics must be a non-empty list of text entries.')
    return errors


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_timeline(segments, duration, label):
    errors = []
    prev = 0
    for index, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            errors.append(f'Invalid {label}.'); continue
        if not has_text(segment.get('intent')):
            errors.append(f'{label.capitalize()} {index} needs a non-empty intent.')
        a, b = segment.get('start'), segment.get('end')
        if not (is_number(a) and is_number(b)) or a != prev or not b > a:
            errors.append('Invalid or non-contiguous timeline.'); continue
        prev = b
    if prev != duration:
        errors.append('Timeline does not cover target duration.')
    return errors


def validate_video(d):
    errors = []
    duration = d.get('duration_seconds'); shots = d.get('shots')
    if not is_number(duration) or not 3 <= duration <= 600: errors.append('Invalid duration.')
    if d.get('format') not in FORMATS: errors.append('Invalid format.')
    if not has_text(d.get('concept')): errors.append('Missing concept.')
    if not isinstance(shots, list) or not shots: errors.append('Missing shots.'); shots = []
    errors.extend(validate_timeline(shots, duration, 'shot'))
    return errors


def validate_review(d):
    errors = []
    subject = d.get('subject')
    if not isinstance(subject, dict) or not has_text(subject.get('path')) or not has_text(subject.get('kind')):
        errors.append('subject must record the reviewed path and kind.')
    checks = d.get('checks')
    if not isinstance(checks, list) or not checks:
        errors.append('checks must be a non-empty list.')
        checks = []
    seen = set()
    all_clear = True
    for index, check in enumerate(checks, start=1):
        if not isinstance(check, dict):
            errors.append(f'Check {index} must be an object.'); all_clear = False; continue
        check_id = check.get('id')
        if not has_text(check_id) or check_id in seen:
            errors.append(f'Check {index} needs a unique id.')
        seen.add(check_id)
        if not has_text(check.get('label')):
            errors.append(f'Check {index} needs a label.')
        status = check.get('status')
        if status not in CHECK_STATUSES:
            errors.append(f'Check {index} status must be one of: {", ".join(CHECK_STATUSES)}.'); all_clear = False; continue
        if status in ('PASS', 'FAIL') and not has_text(check.get('finding')):
            errors.append(f'Check {index} needs a recorded finding for status {status}.')
        if status not in ('PASS', 'N/A'):
            all_clear = False
    required = {check_id for check_id, _ in REVIEW_CHECKS}
    missing = sorted(required - seen)
    if missing:
        errors.append('Missing required checks: ' + ', '.join(missing) + '.')
    for field in ('defects', 'revisions', 'known_limitations'):
        if not isinstance(d.get(field), list):
            errors.append(f'{field} must be a list.')
    for field in ('owner_approved', 'publication_ready'):
        if not isinstance(d.get(field), bool):
            errors.append(f'{field} must be true or false.')
    if d.get('publication_ready') is True and not (all_clear and not missing and d.get('owner_approved') is True):
        errors.append('publication_ready requires every check PASS or N/A and owner_approved true.')
    return errors


def validate_handoff(d):
    errors = []
    if d.get('tool') not in HANDOFF_TOOLS:
        errors.append('Unknown handoff tool.')
    if d.get('executed') is not False:
        errors.append('A handoff brief must record executed: false; execution is confirmed only by the tool itself.')
    source = d.get('source_brief')
    if not isinstance(source, dict) or not has_text(source.get('concept')) or source.get('format') not in FORMATS \
            or not is_number(source.get('duration_seconds')):
        errors.append('source_brief must record concept, format and duration_seconds.')
        source = {}
    items = d.get('items')
    if not isinstance(items, list) or not items:
        errors.append('Missing handoff items.'); items = []
    errors.extend(validate_timeline(items, source.get('duration_seconds'), 'item'))
    approvals = d.get('approvals')
    if not isinstance(approvals, dict) or not all(isinstance(approvals.get(k), bool) for k in ('cost', 'upload')):
        errors.append('approvals must record cost and upload as true or false.')
    return errors


VALIDATORS = {'campaign': validate_campaign, 'video': validate_video, 'review': validate_review, 'handoff': validate_handoff}


def validate(d):
    if not isinstance(d, dict): return ['Brief must be a JSON object.']
    errors=[]
    if type(d.get('schema_version')) is not int or d['schema_version'] != 1:
        errors.append('Unsupported schema version.')
    if d.get('status')!='draft' or d.get('approval_required') is not True: errors.append('Draft status and approval gate required.')
    validator = VALIDATORS.get(d.get('kind'))
    if validator is None:
        errors.append('Unknown kind.')
    else:
        errors.extend(validator(d))
    return errors

def main():
    p=argparse.ArgumentParser(description='Local marketing and creative draft generator (no network calls).')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('doctor', help='Check profiles, skills and integrations')
    c=sub.add_parser('campaign', help='Create a campaign brief draft in work/'); c.add_argument('--name',required=True); c.add_argument('--goal',required=True); c.add_argument('--audience',required=True); c.add_argument('--brand',default='mint-air',help='Brand profile name from profiles/')
    v=sub.add_parser('video', help='Create a video plan draft in work/'); v.add_argument('--name',required=True); v.add_argument('--concept',required=True); v.add_argument('--duration',type=int,required=True); v.add_argument('--format',choices=FORMATS,default='9:16'); v.add_argument('--style',default='night-drive',help='Style preset name from profiles/')
    r=sub.add_parser('review', help='Create a QA review record for a brief in work/'); r.add_argument('path',type=Path); r.add_argument('--name',required=True)
    h=sub.add_parser('handoff', help='Create a Kling or Descript handoff brief from a video brief'); h.add_argument('path',type=Path); h.add_argument('--tool',choices=HANDOFF_TOOLS,required=True); h.add_argument('--name',required=True)
    q=sub.add_parser('validate', help='Check the structure of any studio JSON brief'); q.add_argument('path',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='doctor':
            names=profile_names()
            for n in names: profile(n)
            skills=list((ROOT/'.agents/skills').glob('*/SKILL.md'))
            print(f'Python {sys.version.split()[0]}; {len(skills)} local skills found; profiles: {", ".join(names)}; no external integrations active.')
            return 0 if len(skills)==5 and {'mint-air','night-drive'} <= set(names) else 1
        if a.cmd=='validate':
            errors=validate(load(a.path)); print('\n'.join(errors) if errors else 'PASS: draft structure only. Human review still required.'); return int(bool(errors))
        if a.cmd=='campaign': data=campaign(a.goal,a.audience,a.brand)
        elif a.cmd=='video': data=video(a.concept,a.duration,a.format,a.style)
        elif a.cmd=='review': data=review(load(a.path),a.path)
        else: data=handoff(load(a.path),a.tool)
        errors=validate(data)
        if errors: raise ValueError('; '.join(errors))
        path=save(a.name,data); print(path)
        if a.cmd=='review':
            structure=data['checks'][0]
            print(f"structure: {structure['status']} — {structure['finding']} Remaining checks are NOT CHECKED until a reviewer records findings.")
        return 0
    except (OSError,ValueError) as e:
        print(f'Error: {e}',file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
