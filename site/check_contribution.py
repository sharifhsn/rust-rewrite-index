"""Check contribution files against the catalog and GitHub.

Usage: python3 site/check_contribution.py [--facts FACTS.json] contributions/FILE.json [...]
With no arguments every file in contributions/ is checked. Needs the `gh` CLI,
signed in, unless --facts supplies the GitHub facts: the merger fetches them
itself and runs this check offline in a sandbox. Exit status 1 on any failure.
"""
import json, sys
from pathlib import Path
import contributions as contrib
from contributions import DIR, kind, rewrite_problems, project_problems, filename, GITHUB_REPO
from discovery import load_projects
from research_records import apply_reviews
from attempt_records import ledger, include_candidates
from merge_discovered_reviews import repo_facts, rust_enough, github_repo
from repo_stats import upstream_repos


def base_catalog(skip):
    """The catalog as the site builds it, with every contribution except the files in skip."""
    projects = load_projects(); apply_reviews(projects)
    include_candidates(projects, ledger('headlines.json'))
    keep = [(f, json.loads(f.read_text())) for f in sorted(DIR.glob('*.json')) if f.name not in skip]
    keep.sort(key=lambda item: (str(item[1].get('submitted', '')), item[0].name))
    real = contrib.load
    contrib.load = lambda: keep
    try: contrib.apply_contributions(projects)
    finally: contrib.load = real
    return projects


def read(path):
    try: return json.loads(path.read_text()), []
    except (OSError, UnicodeDecodeError) as e: return None, [f'Cannot read the file: {e}']
    except json.JSONDecodeError as e: return None, [f'Not valid JSON: {e}']


def check_project(path, record, by_id, cache):
    out = project_problems(record, by_id)
    if out: return out
    pid = record['project']
    if path.name != pid + '.json': out.append(f'Name the file contributions/{pid}.json')
    if 'repo' in record:
        repo = '/'.join(GITHUB_REPO.match(record['repo']).groups())
        facts = facts_for(repo, cache)
        if not facts or not facts.get('exists'): return out + [f'GitHub repository {repo} was not found or is private']
        if facts['full_name'].lower() != repo.lower():
            out.append(f'The repository moved: use https://github.com/{facts["full_name"]}')
        mapped = upstream_repos()
        for p in by_id.values():
            other = (github_repo(p.get('upstream') or '') or p.get('github_repo') or mapped.get(p['id']) or '').lower()
            if p['id'] != pid and other == repo.lower():
                out.append(f'{repo} is already in the index as {p["id"]}: https://riir.sharifhsn.dev/projects/{p["id"]}/')
    if pid not in by_id:
        names = {p['name'].casefold(): p['id'] for p in by_id.values()}
        if record['name'].casefold() in names:
            out.append(f'A project named {record["name"]} is already in the index as {names[record["name"].casefold()]}')
    return out


def check_rewrite(path, record, by_id, cache):
    out = rewrite_problems(record, by_id)
    if out: return out
    expected = filename(record['project'], record['url'])
    if path.name.lower() != expected: out.append(f'Name the file contributions/{expected}')
    p = by_id[record['project']]
    listed = any(c['url'].rstrip('/').casefold() == record['url'].rstrip('/').casefold() for c in p['cases'])
    if record.get('remove'):
        if not listed: out.append(f'{record["url"]} is not listed on {p["name"]}, so there is nothing to remove')
        return out
    repo = github_repo(record['url'])
    if not repo: return out + ['url must be a github.com repository so the checks can read it']
    facts = facts_for(repo, cache)
    if not facts or not facts.get('exists'):
        return out + [f'GitHub repository {repo} was not found or is private']
    if facts['full_name'].lower() != repo.lower():
        out.append(f'The repository moved: use https://github.com/{facts["full_name"]}')
    if not rust_enough(facts, record['status']):
        need = 'contain Rust' if record['status'] in ('component', 'ported') else \
               'have Rust as its main language, a root Cargo.toml, or at least 30% Rust'
        out.append(f'{repo} must {need} (GitHub reports {facts["language"]}, '
                   f'{facts["rust_share"]:.0%} Rust, root Cargo.toml: {facts["root_cargo"]})')
    if facts.get('archived') and not listed: out.append(f'{repo} is archived; submit a maintained repository')
    return out


FACTS = None  # {owner/repo: facts} when the merger runs this offline


def facts_for(repo, cache):
    if FACTS is not None:
        return next((v for k, v in FACTS.items() if k.lower() == repo.lower()), None)
    return repo_facts(repo, cache, False)


def check(paths):
    """{file name: [problems]} for the given contribution files, checked together."""
    paths = [Path(a) for a in paths]
    by_id = {p['id']: p for p in base_catalog({f.name for f in paths})}
    cache, results, records = {}, {}, {}
    for f in paths:
        if kind(f) is None:
            results[f.name] = ['Name the file contributions/PROJECT.json or contributions/PROJECT--OWNER--REPO.json, lowercase']
            continue
        record, err = read(f)
        if err: results[f.name] = err
        else: records[f] = record
    # Projects first, so rewrites in the same pull request can name a project it adds.
    for f, record in records.items():
        if kind(f) != 'project': continue
        results[f.name] = check_project(f, record, by_id, cache)
        if not results[f.name]:
            contrib.apply_project(list(by_id.values()), by_id, record)
    for f, record in records.items():
        if kind(f) != 'rewrite': continue
        results[f.name] = check_rewrite(f, record, by_id, cache)
        if not results[f.name]: contrib.apply_rewrite(by_id, record)
    return results


def main(args):
    global FACTS
    if args[:1] == ['--facts']:
        FACTS, args = json.loads(Path(args[1]).read_text()), args[2:]
    files = [a for a in args] or sorted(str(f) for f in DIR.glob('*.json'))
    files = [f for f in files if Path(f).exists()]
    results = check(files)
    failed = 0
    for name, issues in results.items():
        failed += bool(issues)
        print(('FAIL ' if issues else 'ok   ') + name)
        for line in issues: print('     - ' + line)
    print(f'{len(results)} checked, {failed} failed')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
