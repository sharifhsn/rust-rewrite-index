"""Combine the reproducible systems snapshot with the discussion-sourced catalog."""
import json,re
from datetime import date
from repo_stats import ROOT
from research_records import public_link, STATUS_ORDER

def load_projects():
    projects=json.loads((ROOT/'catalog.json').read_text())
    path=ROOT/'research/discovered-projects.json'
    if not path.exists():return projects
    ids={p['id'] for p in projects}
    reviews_path=ROOT/'research/discovered-reviews.json'
    reviews=json.loads(reviews_path.read_text()) if reviews_path.exists() else {}
    discovered=json.loads(path.read_text())
    if not set(reviews)<=set(discovered):raise ValueError('Discovered-review ledger names unknown projects')
    for key,p in discovered.items():
        review=reviews.get(key)
        if review and not p['cases'] and not p.get('review'):
            date.fromisoformat(review['checked'])
            if not review['note'].strip() or not review['sources'] or any(not s['title'] or not public_link(s['url']) for s in review['sources']):
                raise ValueError(f'Incomplete review evidence: {key}')
            for c in review['cases']:
                if c['status'] not in STATUS_ORDER or not c['name'] or not c['note'] or not public_link(c['url']):
                    raise ValueError(f'Incomplete Rust relationship: {key}')
                c.setdefault('checked',review['checked'])
            p['cases']=sorted(review['cases'],key=lambda c:STATUS_ORDER.index(c['status']))
            p['review']={f:review[f] for f in ('checked','note','sources')}
        if key in ids or p['id']!=key or not re.fullmatch(r'[a-z0-9][a-z0-9.+-]*',key):
            raise ValueError(f'Conflicting discovery ID: {key}')
        ids.add(key)
        d=p['discovery']
        date.fromisoformat(d['added'])
        refs=d['submissions']
        if len({r['url'] for r in refs})<2 or not d['discussion']['note'].strip():
            raise ValueError(f'Incomplete discussion evidence: {key}')
        for r in [d['mention'],d['discussion'],*refs]:
            if not r['title'] or not public_link(r['url']):raise ValueError(f'Invalid discovery source: {key}')
        if p['cases']:
            p['status']=min((c['status'] for c in p['cases']),key=STATUS_ORDER.index)
            for c in p['cases']:c.setdefault('issues',[])
        else:p['status']='searched' if p.get('review') else 'unassessed'
        projects.append(p)
    return projects
