"""Combine reviewer decisions and dated source comparisons with the original survey."""
import json,re
from datetime import date
from repo_stats import ROOT, github_repo
from research_records import STATUS_ORDER, public_link

def ledger(name):
    path=ROOT/'research'/name
    return json.loads(path.read_text()) if path.exists() else {}

def sources_valid(sources):
    return sources and all(s.get('title') and public_link(s['url']) for s in sources)

def include_candidates(projects, audits):
    byid={p['id']:p for p in projects}
    for key,audit in audits.items():
        p=byid[key]
        for candidate in audit.get('additional',[]):
            if candidate['status'] not in STATUS_ORDER or not public_link(candidate['url']):
                raise ValueError(f'Invalid candidate for {key}')
            candidate.setdefault('checked',audit['checked'])
            candidate.setdefault('issues',[])
            p['cases'].append(candidate)
        if p['cases']:
            p['status']=min((c['status'] for c in p['cases']),key=STATUS_ORDER.index)

def apply_rankings(projects, audits, stars, effort_repos, checks):
    """Call include_candidates first, then apply community contributions, then this."""
    lineages=ledger('repository-lineages.json')
    for p in projects:
        for c in p['cases']:
            gh=github_repo(c['url']) or effort_repos.get(c['url'])
            snap=stars.get(gh,{})
            activity=c.get('activity',{})
            c['updated']=(snap.get('lastCommit') or activity.get('commit_date') or '')[:10]
            c['archived']=bool(snap.get('archived',activity.get('archived',False)))
            move=lineages.get(p['id'],{}).get(c['url'])
            if move:
                if not public_link(move['url']) or not sources_valid(move['sources']):raise ValueError('Missing successor evidence')
                date.fromisoformat(move['updated'])
                c['previous_url']=c['url']
                c['lineage']=move
                c.update(url=move['url'],updated=move['updated'],archived=False)
                c.pop('activity',None)
            elif snap.get('archived') and re.search(r'\b(?:moved to|lives on in|migrated to|new home|maintained elsewhere)\b',snap.get('description') or '',re.I):
                c['activity_warning']='The retired repository identifies a possible successor. Its current commit date is awaiting source verification.'
                c['updated']=''
        audit=audits.get(p['id'])
        if audit:
            names=audit['order']
            if len(names)!=len(set(names)):
                raise ValueError(f"Duplicate ranking for {p['id']}: {names}")
            date.fromisoformat(audit['checked'])
            if not audit['reason'].strip() or not sources_valid(audit['sources']):
                raise ValueError(f"Missing ranking evidence for {p['id']}")
            # Reviewed order first; rewrites added or renamed by contributors since the review follow, by status.
            p['cases'].sort(key=lambda c:(names.index(c['name']) if c['name'] in names else len(names),STATUS_ORDER.index(c['status'])))
            p['headline_review']={k:audit[k] for k in ('checked','reason','sources')}
        else:
            # Compare date only within the same kind of relationship. Missing dates sort last.
            p['cases'].sort(key=lambda c:c['updated'],reverse=True)
            p['cases'].sort(key=lambda c:(c['archived'],STATUS_ORDER.index(c['status'])))
        measured=checks.get(p['id'],[])
        for item in measured:
            date.fromisoformat(item['checked'])
            if not sources_valid(item['sources']) or not public_link(item['url']):
                raise ValueError(f"Missing coverage evidence for {p['id']}")
        if measured:p['spot_checks']=measured
