import argparse, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def profile(name):
    return json.loads((ROOT / 'profiles' / (name + '.json')).read_text())

def save(name, data):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', name):
        raise ValueError('Use a 1–80 character name containing only letters, digits, underscores and hyphens.')
    folder = ROOT / 'work'
    folder.mkdir(exist_ok=True)
    path = folder / (name + '.json')
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False); f.write('\n')
    return path

def campaign(goal, audience):
    return {'schema_version':1, 'kind':'campaign', 'status':'draft', 'brand':profile('mint-air'), 'goal':goal, 'audience':audience, 'concepts':[{'angle':a,'evidence':[], 'status':'hypothesis'} for a in ['Design before equipment selection','Comfort tailored to the home','Guidance for premium system decisions']], 'cta':'Request a consultation (verify availability)', 'metrics':['qualified inquiries','consultation conversion rate'], 'approval_required':True}

def video(concept, duration, fmt):
    if not 3 <= duration <= 600: raise ValueError('Duration must be between 3 and 600 seconds.')
    cuts=[0,round(duration*.2,2),round(duration*.65,2),duration]
    return {'schema_version':1,'kind':'video','status':'draft','concept':concept,'format':fmt,'duration_seconds':duration,'style':profile('night-drive'),'shots':[{'start':cuts[i],'end':cuts[i+1],'intent':a,'source':None,'source_in':None,'source_out':None} for i,a in enumerate(['Establish atmosphere; subtle push-in','Hero gesture; selective purple trail and slow motion','Resolve movement; clean ending or CTA'])],'approval_required':True}

def validate(d):
    if not isinstance(d, dict): return ['Brief must be a JSON object.']
    errors=[]
    if d.get('schema_version')!=1: errors.append('Unsupported schema version.')
    if d.get('status')!='draft' or d.get('approval_required') is not True: errors.append('Draft status and approval gate required.')
    if d.get('kind')=='campaign':
        for k in ['goal','audience','cta']:
            if not isinstance(d.get(k),str) or not d[k].strip(): errors.append('Missing '+k)
        for k in ['brand','concepts','metrics']:
            if not d.get(k): errors.append('Missing '+k)
    elif d.get('kind')=='video':
        duration=d.get('duration_seconds'); shots=d.get('shots'); prev=0
        if not isinstance(duration,(int,float)) or isinstance(duration,bool) or not 3<=duration<=600: errors.append('Invalid duration.')
        if d.get('format') not in ['9:16','16:9','1:1']: errors.append('Invalid format.')
        if not isinstance(d.get('concept'),str) or not d['concept'].strip(): errors.append('Missing concept.')
        if not isinstance(shots,list) or not shots: errors.append('Missing shots.'); shots=[]
        for shot in shots:
            if not isinstance(shot,dict): errors.append('Invalid shot.'); continue
            a,b=shot.get('start'),shot.get('end')
            if not all(isinstance(x,(float,int)) and not isinstance(x,bool) for x in [a,b]) or a!=prev or not b>a: errors.append('Invalid or non-contiguous timeline.'); continue
            prev=b
        if prev!=duration: errors.append('Timeline does not cover target duration.')
    else: errors.append('Unknown kind.')
    return errors

def main():
    p=argparse.ArgumentParser(description='Local marketing and creative draft generator (no network calls).')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('doctor'); c=sub.add_parser('campaign'); c.add_argument('--name',required=True); c.add_argument('--goal',required=True); c.add_argument('--audience',required=True)
    v=sub.add_parser('video'); v.add_argument('--name',required=True); v.add_argument('--concept',required=True); v.add_argument('--duration',type=int,required=True); v.add_argument('--format',choices=['9:16','16:9','1:1'],default='9:16')
    q=sub.add_parser('validate'); q.add_argument('path',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='doctor':
            for n in ['mint-air','night-drive']: profile(n)
            skills=list((ROOT/'.agents/skills').glob('*/SKILL.md'))
            print(f'Python {sys.version.split()[0]}; {len(skills)} local skills found; no external integrations active.')
            return 0 if len(skills)==5 else 1
        if a.cmd=='validate':
            errors=validate(json.loads(a.path.read_text())); print('\n'.join(errors) if errors else 'PASS: draft structure only. Human review still required.'); return int(bool(errors))
        data=campaign(a.goal,a.audience) if a.cmd=='campaign' else video(a.concept,a.duration,a.format)
        errors=validate(data)
        if errors: raise ValueError('; '.join(errors))
        print(save(a.name,data)); return 0
    except (OSError,ValueError) as e:
        print(f'Error: {e}',file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
