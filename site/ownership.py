"""Identify possible upstream relationships; only sourced human-reviewed records get badges."""
import json
from urllib.parse import urlsplit
from datetime import date
from repo_stats import ROOT, github_repo, upstream_repos
from discovery import load_projects
from research_records import apply_reviews, public_link
from attempt_records import include_candidates, ledger

def url_key(url):
    return url.rstrip('/').casefold()

def scan():
    projects=load_projects()
    apply_reviews(projects)
    include_candidates(projects,ledger('headlines.json'))
    stars=json.loads((ROOT/'stars.json').read_text())
    upstream=upstream_repos()
    efforts=json.loads((ROOT/'effort-repos.json').read_text())
    result=[]
    for p in projects:
        original=stars.get(github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or upstream.get(p['id']),{})
        host=urlsplit(p['upstream']).hostname or ''
        host=host.removeprefix('www.')
        for c in p['cases']:
            rust=stars.get(github_repo(c['url']) or efforts.get(c['url']),{})
            other=(urlsplit(c['url']).hostname or '').removeprefix('www.')
            signals=[]
            if original.get('owner') and original['owner'].casefold()==(rust.get('owner') or '').casefold():
                signals.append('Matching GitHub owner')
            if host and host not in {'github.com','gitlab.com','codeberg.org','sourceforge.net','docs.rs','debian.org','gnu.org'} and (other==host or other.endswith('.'+host)):
                signals.append('Upstream website domain')
            if c['status']=='ported':signals.append('Indexed upstream port')
            result.append({'id':p['id'],'attempt':c['name'],'url':c['url'],'original_url':original.get('url') or p['upstream'],'original_owner':original.get('owner'),'effort_owner':rust.get('owner'),'fork':rust.get('fork'),'signals':signals})
    result.sort(key=lambda r:(not bool(r['signals']),r['id'],r['attempt']))
    dest=ROOT/'research/ownership-candidates.json'
    tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(result,indent=1)+'\n');tmp.replace(dest)
    return result

def confirmations():
    result={}
    for original, items in ledger('ownership.json').items():
        for url,record in items.items():
            if record.get('state')!='confirmed':continue
            date.fromisoformat(record['checked'])
            if not (record['maintainer'].strip() and record['note'].strip() and record['sources'] and
                    all(s['title'] and public_link(s['url']) for s in record['sources'])):
                raise ValueError('Missing upstream attribution evidence: '+original+' / '+url)
            result[original,url_key(url)]=record
    return result

if __name__=='__main__':
    rows=scan()
    print('Scanned',len(rows),'Rust relationships;',sum(bool(r['signals']) for r in rows),'potential upstream matches.')
