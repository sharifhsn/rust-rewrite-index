"""Check contribution files against the catalog and the repositories they link.

Usage: python3 site/check_contribution.py [--facts FACTS.json] contributions/FILE.json [...]
With no arguments every file in contributions/ is checked. Repositories may be on any
public Git host. GitHub is read with the `gh` CLI, signed in; other hosts with git.
--facts supplies the facts instead: the merger fetches them itself (bot/repo_facts.py)
and runs this check offline in a sandbox. Exit status 1 on any failure.
"""
import json, sys
from pathlib import Path
import contributions as contrib
from contributions import DIR, kind, rewrite_problems, project_problems, filename
from discovery import load_projects
from research_records import apply_reviews
from attempt_records import ledger, include_candidates
from merge_discovered_reviews import rust_enough
from repo_stats import upstream_repos, repo_key, github_repo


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
        repo = repo_key(record['repo'])
        facts = facts_for(repo, cache)
        if not facts or not facts.get('exists'): return out + [f'Repository {record["repo"]} was not found or is private']
        if facts['full_name'].lower() != repo.lower():
            out.append(f'The repository moved: use {web_url(facts["full_name"])}')
        mapped = upstream_repos()
        for p in by_id.values():
            other = (repo_key(p.get('repo') or '') or github_repo(p.get('upstream') or '') or repo_key(p.get('upstream') or '')
                     or p.get('github_repo') or mapped.get(p['id']) or '').lower()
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
    repo = repo_key(record['url'])
    if not repo: return out + ['url must link to the Git repository itself, such as https://github.com/OWNER/REPO, '
                               'https://gitlab.com/GROUP/REPO or https://codeberg.org/OWNER/REPO']
    facts = facts_for(repo, cache)
    if not facts or not facts.get('exists'):
        return out + [f'Repository {record["url"]} was not found or is private']
    if facts['full_name'].lower() != repo.lower():
        out.append(f'The repository moved: use {web_url(facts["full_name"])}')
    if not rust_enough(facts, record['status']):
        need = 'contain Rust' if record['status'] in ('component', 'ported') else \
               'have Rust as its main language, a root Cargo.toml, or at least 30% Rust'
        measure = 'of source files' if facts.get('measure') == 'files' else 'of code'
        out.append(f'{repo} must {need} (found mostly {facts["language"]}, {facts["rust_share"]:.0%} Rust {measure}, '
                   f'root Cargo.toml: {facts["root_cargo"]})')
    if facts.get('archived') and not listed: out.append(f'{repo} is archived; submit a maintained repository')
    return out


FACTS = None  # {repo key: facts} when the merger runs this offline


def web_url(key):
    return 'https://' + (key if '.' in key.split('/')[0] else 'github.com/' + key)


def facts_for(repo, cache):
    if FACTS is not None:
        return next((v for k, v in FACTS.items() if k.lower() == repo.lower()), None)
    if repo not in cache:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'bot'))
        from repo_facts import facts
        cache[repo] = facts(repo)
    return cache[repo]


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
