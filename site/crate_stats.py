"""Read the Cargo.toml and Cargo.lock of every indexed Rust effort on GitHub.

Run by hand (needs `gh` signed in); the site build only reads the result,
crate-deps.json. Repos already read at the same commit are skipped.

    python3 site/crate_stats.py [--refresh] [--limit N]
"""
import fnmatch, json, re, subprocess, sys, time, tomllib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discovery import load_projects
from research_records import apply_reviews
from attempt_records import ledger, include_candidates, apply_rankings
import contributions as contrib
from repo_stats import github_repo

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'crate-deps.json'
DEP_TABLES = ('dependencies', 'dev-dependencies', 'build-dependencies')
WORKERS = 3


def effort_repos():
    """Unique GitHub repos of every indexed Rust effort, as the site lists them."""
    ps = load_projects()
    apply_reviews(ps)
    audits = ledger('headlines.json')
    include_candidates(ps, audits)
    contrib.apply_contributions(ps)
    mapped = json.loads((ROOT / 'effort-repos.json').read_text())
    apply_rankings(ps, audits, json.loads((ROOT / 'stars.json').read_text()), mapped, {})
    return sorted({github_repo(c['url']) or mapped.get(c['url']) for p in ps for c in p['cases']} - {None})


def gh(args, body=None, tries=6):
    """Run `gh api`, backing off on rate limits. Returns (stdout, stderr, code)."""
    for attempt in range(tries):
        r = subprocess.run(['gh', 'api', *args], input=body, capture_output=True, text=True, timeout=300)
        err = r.stderr.lower()
        limited = any(s in err for s in ('rate limit', 'http 403', 'http 429', 'abuse', 'secondary'))
        if r.returncode == 0 or not limited:
            return r.stdout, r.stderr, r.returncode
        wait = min(600, 30 * 2 ** attempt)
        print(f'rate limited, waiting {wait}s', file=sys.stderr)
        time.sleep(wait)
    return r.stdout, r.stderr, r.returncode


def graphql(query):
    out, err, code = gh(['graphql', '--input', '-'], json.dumps({'query': query}))
    try:
        data = json.loads(out) if out.strip() else {}
    except json.JSONDecodeError:
        data = {}
    if not data.get('data') and code:
        raise RuntimeError(err.strip() or 'graphql failed')
    return data.get('data') or {}


def q(s):
    return json.dumps(s)


def owner_name(repo):
    return repo.split('/', 1)


BLOB = '... on Blob{text isTruncated}'


def heads(repos):
    """Default branch and HEAD SHA for each repo, 80 per query."""
    found = {}
    for i in range(0, len(repos), 80):
        chunk = repos[i:i + 80]
        parts = []
        for j, repo in enumerate(chunk):
            o, n = owner_name(repo)
            parts.append(f'r{j}:repository(owner:{q(o)},name:{q(n)}){{nameWithOwner defaultBranchRef{{name target{{oid}}}}}}')
        data = graphql('{' + ' '.join(parts) + '}')
        for j, repo in enumerate(chunk):
            node = data.get(f'r{j}')
            ref = node and node.get('defaultBranchRef')
            found[repo] = dict(full=node['nameWithOwner'], branch=ref['name'], sha=ref['target']['oid']) if ref else None
    return found


def raw(full, sha, path):
    out, err, code = gh(['-H', 'Accept: application/vnd.github.raw', f'repos/{full}/contents/{path}?ref={sha}'])
    return out if code == 0 else None


def blobs(full, sha, paths):
    """Text of each path at sha (None if absent), 40 per query."""
    texts = {}
    o, n = owner_name(full)
    for i in range(0, len(paths), 40):
        chunk = paths[i:i + 40]
        parts = [f'f{j}:object(expression:{q(sha + ":" + p)}){{{BLOB}}}' for j, p in enumerate(chunk)]
        data = graphql(f'{{repository(owner:{q(o)},name:{q(n)}){{' + ' '.join(parts) + '}}')
        repo = data.get('repository') or {}
        for j, p in enumerate(chunk):
            blob = repo.get(f'f{j}')
            if blob and blob.get('isTruncated'):
                texts[p] = raw(full, sha, p)
            else:
                texts[p] = blob.get('text') if blob else None
    return texts


def dirs(full, sha, paths):
    """Subdirectory names of each directory path at sha."""
    o, n = owner_name(full)
    result = {}
    for i in range(0, len(paths), 40):
        chunk = paths[i:i + 40]
        parts = [f'd{j}:object(expression:{q(sha + ":" + p)}){{... on Tree{{entries{{name type}}}}}}' for j, p in enumerate(chunk)]
        data = graphql(f'{{repository(owner:{q(o)},name:{q(n)}){{' + ' '.join(parts) + '}}')
        repo = data.get('repository') or {}
        for j, p in enumerate(chunk):
            tree = repo.get(f'd{j}') or {}
            result[p] = [e['name'] for e in tree.get('entries') or [] if e['type'] == 'tree']
    return result


def parse(text):
    """tomllib reads TOML 1.0; Cargo also accepts TOML 1.1 trailing commas and newlines in inline tables."""
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        relaxed = re.sub(r',(\s*)\}', r'\1}', text)
        relaxed = re.sub(r'\{[^{}\[\]"]*\n[^{}]*\}', lambda m: re.sub(r'\s*\n\s*', ' ', m.group(0)), relaxed)
        relaxed = re.sub(r',(\s*)\}', r'\1}', relaxed)
        return tomllib.loads(relaxed)


def norm(path):
    parts = []
    for seg in path.replace('\\', '/').split('/'):
        if seg in ('', '.'):
            continue
        if seg == '..':
            if parts:
                parts.pop()
            continue
        parts.append(seg)
    return '/'.join(parts)


def expand(full, sha, patterns):
    """Workspace member globs to directory paths."""
    found = set()
    pending = [norm(p).split('/') if norm(p) else [] for p in patterns]
    for _ in range(6):
        literal = [segs for segs in pending if not any(set(s) & set('*?[') for s in segs)]
        found |= {'/'.join(s) for s in literal}
        globbed = [segs for segs in pending if segs not in literal]
        if not globbed:
            break
        splits = []
        for segs in globbed:
            k = next(i for i, s in enumerate(segs) if set(s) & set('*?['))
            splits.append((segs[:k], segs[k].replace('**', '*'), segs[k + 1:]))
        listing = dirs(full, sha, sorted({'/'.join(base) for base, _, _ in splits}))
        pending = []
        for base, pat, rest in splits:
            for name in listing.get('/'.join(base), []):
                if fnmatch.fnmatchcase(name, pat):
                    pending.append(base + [name] + rest)
    return sorted(found)


def dep_names(manifest, renames):
    """{crate: spec} for every dependency table, including target-specific ones."""
    tables = [manifest.get(t) or {} for t in DEP_TABLES]
    for target in (manifest.get('target') or {}).values():
        if isinstance(target, dict):
            tables += [target.get(t) or {} for t in DEP_TABLES]
    out = {}
    for table in tables:
        if not isinstance(table, dict):
            continue
        for key, spec in table.items():
            name = key
            if isinstance(spec, dict):
                if spec.get('package'):
                    name = spec['package']
                elif spec.get('workspace'):
                    name = renames.get(key, key)
            out[name] = spec
    return out


def read_repo(repo, head):
    full, sha = head['full'], head['sha']
    rec = dict(repo=full, branch=head['branch'], sha=sha, read=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               workspace=False, members=0, deps={}, lock=None, error=None)
    files = blobs(full, sha, ['Cargo.toml', 'Cargo.lock'])
    if files['Cargo.lock']:
        try:
            lock = tomllib.loads(files['Cargo.lock'])
            rec['lock'] = sorted({p['name'] for p in lock.get('package', []) if p.get('source')})
        except (tomllib.TOMLDecodeError, KeyError, TypeError) as e:
            rec['lock_error'] = f'Cargo.lock unparseable: {e}'
    if files['Cargo.toml'] is None:
        rec['error'] = 'no root Cargo.toml'
        return rec
    try:
        root = parse(files['Cargo.toml'])
    except tomllib.TOMLDecodeError as e:
        rec['error'] = f'Cargo.toml unparseable: {e}'
        return rec
    manifests = {'Cargo.toml': root}
    ws = root.get('workspace')
    renames = {}
    if isinstance(ws, dict):
        rec['workspace'] = True
        for key, spec in (ws.get('dependencies') or {}).items():
            if isinstance(spec, dict) and spec.get('package'):
                renames[key] = spec['package']
        members = [m for m in expand(full, sha, ws.get('members') or []) if m]
        excluded = [norm(e) for e in ws.get('exclude') or []]
        members = [m for m in members if not any(m == e or m.startswith(e + '/') for e in excluded)]
        paths = [m + '/Cargo.toml' for m in members]
        texts = blobs(full, sha, paths) if paths else {}
        missing = []
        for p in paths:
            text = texts.get(p)
            if text is None:
                missing.append(p)
                continue
            try:
                manifests[p] = parse(text)
            except tomllib.TOMLDecodeError:
                missing.append(p)
        rec['members'] = len(manifests) - (0 if 'package' in root else 1)
        if missing:
            rec['unread_members'] = missing
    local = {m['package']['name'] for m in manifests.values()
             if isinstance(m.get('package'), dict) and isinstance(m['package'].get('name'), str)}
    deps = {}
    for path, manifest in manifests.items():
        for name, spec in dep_names(manifest, renames).items():
            if name in local:
                continue
            if isinstance(spec, dict) and 'path' in spec and not any(k in spec for k in ('version', 'git', 'workspace')):
                continue
            deps.setdefault(name, path)
    rec['deps'] = dict(sorted(deps.items()))
    return rec


def save(cache):
    lines = [f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in sorted(cache.items())]
    CACHE.write_text('{\n' + ',\n'.join(lines) + '\n}\n')


def main():
    refresh = '--refresh' in sys.argv
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    repos = effort_repos()[:limit]
    print(f'{len(repos)} repos', file=sys.stderr)
    found = heads(repos)
    todo = []
    for repo in repos:
        head = found.get(repo)
        if head is None:
            cache[repo] = dict(repo=repo, sha=None, read=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                               error='repository or default branch not found')
        elif refresh or (cache.get(repo) or {}).get('sha') != head['sha'] or str((cache.get(repo) or {}).get('error') or '').startswith(('read failed', 'Cargo.toml unparseable')):
            todo.append(repo)
    for stale in set(cache) - set(repos):
        if limit is None:
            del cache[stale]
    print(f'{len(todo)} to read', file=sys.stderr)

    def one(repo):
        try:
            return repo, read_repo(repo, found[repo])
        except Exception as e:  # keep going; record why
            return repo, dict(repo=found[repo]['full'], sha=found[repo]['sha'], branch=found[repo]['branch'],
                              read=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), error=f'read failed: {e}'[:300])
    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for repo, rec in pool.map(one, todo):
            cache[repo] = rec
            done += 1
            if done % 50 == 0:
                save(cache)
                print(f'{done}/{len(todo)}', file=sys.stderr)
    save(cache)
    ok = sum(1 for r in cache.values() if r.get('deps') is not None and not r.get('error'))
    print(f'{len(cache)} repos, {ok} with Cargo.toml, {sum(1 for r in cache.values() if r.get("lock"))} with Cargo.lock')


if __name__ == '__main__':
    main()
