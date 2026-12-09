"""Check community submissions against the catalog and GitHub.

Usage: python3 check_contribution.py [contributions/FILE.json ...]
With no arguments every file in contributions/ is checked. Needs the `gh` CLI
(signed in locally, or GH_TOKEN in GitHub Actions). Exit status 1 on any failure.
"""
import json, sys
from pathlib import Path
from contributions import DIR, problems, filename
from discovery import load_projects
from research_records import apply_reviews
from merge_discovered_reviews import repo_facts, rust_enough, github_repo

def check(path, projects, cache):
    by_id = {p['id']: p for p in projects}
    try: record = json.loads(path.read_text())
    except json.JSONDecodeError as e: return [f'Not valid JSON: {e}']
    out = problems(record, by_id)
    if out: return out
    repo = github_repo(record['url'])
    if not repo: return ['url must be a github.com repository so the checks can read it']
    expected = filename(record['project'], record['url'])
    if path.name.lower() != expected: out.append(f'Name the file contributions/{expected}')
    p = by_id[record['project']]
    if any(c['url'].rstrip('/').casefold() == record['url'].rstrip('/').casefold() for c in p['cases']):
        out.append(f'{record["url"]} is already listed on {p["name"]}')
    facts = repo_facts(repo, cache, False)
    if not facts or not facts.get('exists'):
        return out + [f'GitHub repository {repo} was not found or is private']
    if facts['full_name'].lower() != repo.lower():
        out.append(f'The repository moved: use https://github.com/{facts["full_name"]}')
    if not rust_enough(facts, record['status']):
        need = 'contain Rust' if record['status'] in ('component', 'ported') else \
               'have Rust as its main language, a root Cargo.toml, or at least 30% Rust'
        out.append(f'{repo} must {need} (GitHub reports {facts["language"]}, '
                   f'{facts["rust_share"]:.0%} Rust, root Cargo.toml: {facts["root_cargo"]})')
    if facts.get('archived'): out.append(f'{repo} is archived; submit a maintained repository')
    return out

def main(args):
    projects = load_projects(); apply_reviews(projects)
    files = [Path(a) for a in args] or sorted(DIR.glob('*.json'))
    files = [f for f in files if f.suffix == '.json' and f.exists()]
    cache, failed = {}, 0
    for f in files:
        issues = check(f, projects, cache)
        failed += bool(issues)
        print(('FAIL ' if issues else 'ok   ') + f.name)
        for line in issues: print('     - ' + line)
    print(f'{len(files)} checked, {failed} failed')
    return 1 if failed else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
