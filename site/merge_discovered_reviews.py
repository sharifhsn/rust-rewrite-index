"""Validate batch research for discovered projects and merge it into research/discovered-reviews.json.

Each case repository on GitHub must exist and be Rust: its primary language is Rust or
it has a Cargo.toml at the root. Cases that fail are dropped and listed in the report.
Usage: python3 merge_discovered_reviews.py [--offline]
"""
import json, subprocess, sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from research_records import STATUS_ORDER, public_link

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'research/discovered-reviews/out'
LEDGER = ROOT/'research/discovered-reviews.json'
REPORT = ROOT/'research/discovered-reviews/merge-report.json'
CACHE = ROOT/'research/discovered-reviews/repo-cache.json'
WAVE1 = {f'batch-{n:02d}.json' for n in (1, 4, 5, 6, 8, 10, 11, 15, 16)}
CORRECTIONS = ROOT/'research/discovered-reviews/corrections.json'

def gh(path):
    r = subprocess.run(['gh','api',path],capture_output=True,text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None

def github_repo(url):
    u = urlsplit(url)
    if u.hostname not in ('github.com','www.github.com'): return None
    parts = [p for p in u.path.split('/') if p]
    return '/'.join(parts[:2]).removesuffix('.git') if len(parts) >= 2 else None

def repo_facts(repo, cache, offline):
    if repo in cache or offline: return cache.get(repo)
    meta = gh(f'repos/{repo}')
    if not meta:
        cache[repo] = {'exists': False}
    else:
        langs = gh(f'repos/{meta["full_name"]}/languages') or {}
        share = langs.get('Rust', 0) / max(1, sum(langs.values()))
        root = gh(f'repos/{meta["full_name"]}/contents') or []
        cargo = any(isinstance(f,dict) and f.get('name') == 'Cargo.toml' for f in root)
        cache[repo] = {'exists': True, 'full_name': meta['full_name'], 'language': meta.get('language'),
                       'rust_share': round(share, 3), 'root_cargo': cargo, 'archived': meta.get('archived', False)}
    return cache[repo]

def rust_enough(facts, status):
    """A whole-project effort must be mainly Rust; a component or port needs Rust in the repo."""
    if status in ('component', 'ported'):
        return facts['rust_share'] > 0
    return facts['language'] == 'Rust' or facts['root_cargo'] or facts['rust_share'] >= 0.3

def main():
    offline = '--offline' in sys.argv
    discovered = json.loads((ROOT/'research/discovered-projects.json').read_text())
    pending = {k for k,v in discovered.items() if not v['cases'] and not v.get('review')}
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    corrections = json.loads(CORRECTIONS.read_text()) if CORRECTIONS.exists() else {}
    ledger, dropped, rejected, corrected = {}, [], [], []
    for batch in sorted(OUT.glob('batch-*.json')) + sorted(OUT.glob('recheck-*.json')):
        for key, rec in json.loads(batch.read_text()).items():
            if key in ledger and not batch.name.startswith('recheck-'):
                rejected.append({'id': key, 'batch': batch.name, 'reason': 'duplicate record'}); continue
            if key not in pending:
                rejected.append({'id': key, 'batch': batch.name, 'reason': 'not an unassessed discovered project'}); continue
            try:
                date.fromisoformat(rec['checked'])
                sources = [s for s in rec['sources'] if s.get('title') and public_link(s.get('url',''))]
                if batch.name in WAVE1:
                    # First-wave searches ran under GitHub search rate limits; their cited search
                    # URLs cannot be confirmed as executed, so keep only the pages that were opened.
                    opened = [s for s in sources if 'github.com/search' not in s['url']]
                    if opened: sources = opened
                assert rec['note'].strip() and sources
            except Exception as e:
                rejected.append({'id': key, 'batch': batch.name, 'reason': f'bad record: {e!r}'}); continue
            cases = []
            for c in rec.get('cases', []):
                problem = None
                fix = next((x for x in corrections.get(key, []) if x['url'] == c.get('url')), None)
                if fix:
                    corrected.append({'id': key, 'url': c.get('url'), **fix})
                    if fix['action'] == 'drop': continue
                    c = {**c, 'status': fix['status']}
                if c.get('status') not in STATUS_ORDER or not c.get('name') or not c.get('note') or not public_link(c.get('url','')):
                    problem = 'incomplete case'
                else:
                    repo = github_repo(c['url'])
                    if repo:
                        facts = repo_facts(repo, cache, offline)
                        if not facts or not facts['exists']: problem = 'repository not found'
                        elif not rust_enough(facts, c['status']):
                            problem = f'not Rust enough for {c["status"]} (language {facts["language"]}, Rust share {facts["rust_share"]})'
                        elif facts['full_name'].lower() != repo.lower():
                            c = {**c, 'url': 'https://github.com/' + facts['full_name']}
                if problem:
                    dropped.append({'id': key, 'case': c.get('name'), 'url': c.get('url'), 'reason': problem})
                else:
                    cases.append({k: c[k] for k in ('name','url','status','note')})
            ledger[key] = {'checked': rec['checked'], 'note': rec['note'].strip(), 'sources': sources, 'cases': cases}
    CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True))
    LEDGER.write_text(json.dumps(dict(sorted(ledger.items())), indent=1, ensure_ascii=False))
    report = {'reviewed': len(ledger), 'pending': len(pending), 'missing': sorted(pending - set(ledger)),
              'with_cases': sum(bool(v['cases']) for v in ledger.values()),
              'searched_empty': sum(not v['cases'] for v in ledger.values()),
              'dropped_cases': dropped, 'rejected_records': rejected, 'corrections': corrected}
    REPORT.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(f"{report['reviewed']}/{report['pending']} reviewed, {report['with_cases']} with cases, "
          f"{report['searched_empty']} searched empty, {len(dropped)} cases dropped, {len(rejected)} records rejected")

if __name__ == '__main__':
    main()
