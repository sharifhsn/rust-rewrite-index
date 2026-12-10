"""Find well-known software that the index is missing: GitHub stars first, then HN and Reddit.

  python3 site/discover_stars.py harvest [--min-stars 5000]   every non-Rust, non-fork, unarchived repo at or above the bar
  python3 site/discover_stars.py social                       Hacker News and Reddit submissions for each candidate
  python3 site/discover_stars.py qualify                      candidates people actually discussed, most-starred first
  python3 site/discover_stars.py batches N [SIZE]             the next N batches of unassessed candidates for review agents
  python3 site/discover_stars.py merge                        validate the agents' records into research/discovered-*.json
  python3 site/discover_stars.py stars                        add GitHub facts to stars.json for repositories it lacks

Work files go to $RIIR_DISCOVERY (default ~/.cache/riir-discovery). Every stage resumes where it stopped.
A repository qualifies when it was submitted at least twice across Hacker News and Reddit and
those threads hold at least MIN_COMMENTS comments in all: stars alone can be bought or farmed,
discussion is harder to fake. Mirror subreddits that repost HN are not counted.
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = Path(os.environ.get('RIIR_DISCOVERY', Path.home()/'.cache/riir-discovery')); WORK.mkdir(parents=True, exist_ok=True)
REPOS, SOCIAL, QUALIFIED = WORK/'repos.json', WORK/'social.json', WORK/'qualified.json'
MIN_COMMENTS = 20
UA = {'User-Agent': 'riir-discovery/1.0 (+https://riir.sharifhsn.dev)'}
MIRRORS = {'hypeurls', 'patient_hackernews', 'hackernews', 'hackernewsbot', 'hn_bot', 'ycombinator', 'hackerdigest',
           'programmingtil', 'github_trending', 'githubtrending', 'opensourcebot', 'tldr_bot', 'autonewspaper', 'newsbotbot'}
LISTY = re.compile(r'\b(awesome|curated list|list of|cheat ?sheet|interview|roadmap|tutorials?|courses?|books?|'
                   r'resources|guide to|learn(ing)? path|leetcode|algorithms? implemented|dotfiles|public apis)\b', re.I)


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, data):
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False)); tmp.replace(path)


def gh(path):
    for _ in range(30):
        r = subprocess.run(['gh', 'api', path], capture_output=True, text=True)
        if r.returncode == 0: return json.loads(r.stdout)
        time.sleep(30 if 'rate limit' in (r.stdout + r.stderr).lower() else 5)
    raise RuntimeError(f'gh api {path} kept failing')


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get('error'):
                if 'timeout' not in str(data['error']).lower(): return None   # a bad query won't improve on retry
                raise ValueError(data['error'])
            return data
        except Exception:
            time.sleep(3 * (i + 1))
    return None


# ------------------------------------------------------------------ harvest
def harvest(min_stars):
    """Walk star bands from the top down; each band stays under the search API's 1000-result cap."""
    repos = load(REPOS, {})
    hi = None
    while True:
        q = f'stars:{min_stars}..{hi}' if hi else f'stars:>={min_stars}'
        q += ' fork:false archived:false -language:Rust'
        first = gh('search/repositories?per_page=100&sort=stars&order=desc&q=' + urllib.parse.quote(q))
        total, items, page = first['total_count'], first['items'], 1
        while len(items) < min(total, 1000) and page < 10:
            page += 1; time.sleep(2.1)
            items += gh(f'search/repositories?per_page=100&sort=stars&order=desc&page={page}&q=' + urllib.parse.quote(q))['items']
        for i in items:
            repos[i['full_name']] = dict(stars=i['stargazers_count'], language=i.get('language'),
                                         description=(i.get('description') or '')[:300], homepage=i.get('homepage') or '',
                                         topics=i.get('topics') or [], created=i['created_at'][:10], pushed=i['pushed_at'][:10])
        save(REPOS, repos)
        low = min(i['stargazers_count'] for i in items) if items else min_stars
        print(f'band {q!r}: {total} total, {len(items)} read, lowest {low}; {len(repos)} repos', flush=True)
        if total <= 1000 or low <= min_stars: break
        hi = low   # the next band starts at the lowest count seen; repeats are keyed away
        time.sleep(2.1)


# ------------------------------------------------------------------ filter
def indexed_keys():
    """Lowercased owner/repo of every original already in the index, plus its names."""
    sys.path.insert(0, str(ROOT))
    from repo_stats import github_repo, upstream_repos
    from discovery import load_projects
    import contributions
    ps = load_projects(); contributions.apply_contributions(ps)
    mapped = upstream_repos()
    keys = {(github_repo(p.get('upstream') or '') or (p.get('github_repo') or '').lower() or mapped.get(p['id']) or '').lower() for p in ps}
    sites = {site(p.get('upstream') or '') for p in ps}
    return keys - {''}, {p['name'].casefold() for p in ps} | {p['id'] for p in ps}, sites - {None}


def site(url):
    """host/path of a project home page, without www. or a trailing slash; None for code hosts."""
    if not url: return None
    u = urllib.parse.urlsplit(url if '://' in url else 'https://' + url)
    host = (u.hostname or '').removeprefix('www.')
    if not host or host in ('github.com', 'gitlab.com', 'codeberg.org', 'sourceforge.net', 'bitbucket.org'): return None
    return host + u.path.rstrip('/')


def pool():
    keys, names, sites = indexed_keys()
    out = {}
    for full, r in load(REPOS, {}).items():
        name = full.split('/')[1]
        if full.lower() in keys or name.casefold() in names or site(r['homepage']) in sites: continue
        if not r['language'] or r['language'] in ('Markdown', 'Jupyter Notebook', 'TeX'): continue
        if LISTY.search(full + ' ' + r['description']) or {'awesome', 'awesome-list', 'list', 'books', 'tutorial', 'interview'} & set(r['topics']):
            continue
        out[full] = r
    return out


# ------------------------------------------------------------------ social
def hn(prefix):
    url = ('https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=100&restrictSearchableAttributes=url&query='
           + urllib.parse.quote(prefix))
    data = get(url)
    if data is None: return None
    want = prefix.lower()
    return [dict(title=h.get('title') or '', url=f'https://news.ycombinator.com/item?id={h["objectID"]}', target=h.get('url') or '',
                 date=(h.get('created_at') or '')[:10], comments=h.get('num_comments') or 0, points=h.get('points') or 0)
            for h in data['hits'] if want in (h.get('url') or '').lower()]


def reddit(prefix):
    url = ('https://arctic-shift.photon-reddit.com/api/posts/search?limit=100&fields=id,title,subreddit,num_comments,score,url,created_utc&url='
           + urllib.parse.quote('https://' + prefix, safe=':/'))
    data = get(url)
    if data is None: return None
    return [dict(title=p.get('title') or '', url=f'https://www.reddit.com/r/{p.get("subreddit")}/comments/{p["id"]}/',
                 target=p.get('url') or '', subreddit=p.get('subreddit') or '',
                 date=time.strftime('%Y-%m-%d', time.gmtime(p.get('created_utc') or 0)), comments=p.get('num_comments') or 0,
                 points=p.get('score') or 0)
            for p in data['data'] if (p.get('subreddit') or '').lower() not in MIRRORS and not (p.get('subreddit') or '').lower().startswith('u_')]


def homepage_prefix(home):
    u = urllib.parse.urlsplit(home if '://' in home else 'https://' + home)
    host = (u.hostname or '').removeprefix('www.')
    if not host or host.endswith(('github.com', 'github.io', 'gitlab.com', 'npmjs.com', 'pypi.org', 'crates.io', 'docs.rs',
                                   'readthedocs.io', 'gitbook.io', 'vercel.app', 'netlify.app', 'medium.com', 'x.com', 'twitter.com')):
        return None
    path = u.path.strip('/')
    return host + ('/' + path if path else '')


def lookup(full, r):
    prefixes = [f'github.com/{full}'] + ([p] if (p := homepage_prefix(r['homepage'])) else [])
    hits, failed = [], False
    for p in prefixes:
        got = hn(p); time.sleep(0.4)
        if got is None: failed = True
        else: hits += [dict(h, site='hn') for h in got]
    if sum(h['comments'] for h in hits) < MIN_COMMENTS or len(hits) < 2:
        for p in prefixes:
            got = reddit(p); time.sleep(1.2)
            if got is None: failed = True
            else: hits += [dict(h, site='reddit') for h in got]
    seen, uniq = set(), []
    for h in sorted(hits, key=lambda h: -h['comments']):
        if h['url'] not in seen: seen.add(h['url']); uniq.append(h)
    return dict(failed=failed, hits=uniq[:25], submissions=len(uniq), comments=sum(h['comments'] for h in uniq))


def social(limit=None, workers=3):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    done = load(SOCIAL, {})
    todo = sorted(pool().items(), key=lambda kv: -kv[1]['stars'])
    todo = [(k, r) for k, r in todo if k not in done][:limit]
    print(f'{len(done)} done, {len(todo)} to look up', flush=True)
    with ThreadPoolExecutor(workers) as ex:
        futures = {ex.submit(lookup, full, r): full for full, r in todo}
        for n, f in enumerate(as_completed(futures), 1):
            done[futures[f]] = f.result()
            if n % 100 == 0:
                save(SOCIAL, done); print(f'{n}/{len(todo)} {futures[f]}', flush=True)
    save(SOCIAL, done)


def qualify():
    repos, done = load(REPOS, {}), load(SOCIAL, {})
    current = pool()
    out = []
    for full, s in done.items():
        if full not in current: continue
        if s['submissions'] >= 2 and s['comments'] >= MIN_COMMENTS:
            out.append(dict(repo=full, **repos[full], submissions=s['submissions'], comments=s['comments'], threads=s['hits'][:6]))
    out.sort(key=lambda r: -r['stars'])
    save(QUALIFIED, out)
    failed = sum(1 for k, s in done.items() if s['failed'])
    print(f'{len(out)} qualified of {len(done)} looked up ({failed} with a failed lookup); pool {len(current)}')


# ------------------------------------------------------------------ review batches and merge
BATCHES = WORK/'batches'
CATS = {'Compilers & runtimes', 'Containers & virtualization', 'Databases & indexing', 'Filesystems & storage',
        'Graphics & devices', 'Kernels & boot', 'Libraries & formats', 'Monitoring & resilience', 'Networks & protocols',
        'Packages & source control', 'Security & identity', 'Servers & proxies', 'Shells & utilities', 'System services',
        'Developer tools', 'Web frameworks', 'AI & machine learning', 'Applications', 'Graphics & media', 'Productivity',
        'Scientific computing', 'Games'}
CASE_STATUS = ('ported', 'implementation', 'underway', 'component', 'alternative')


def outputs():
    out = {}
    for f in sorted(BATCHES.glob('out-*.json')):
        try: out.update(json.loads(f.read_text()))
        except ValueError as e: print(f'{f.name}: {e}')
    return out


def batches(count, size=25):
    BATCHES.mkdir(exist_ok=True)
    sent = set()
    for f in BATCHES.glob('in-*.json'): sent |= {r['repo'] for r in json.loads(f.read_text())}
    todo = [r for r in load(QUALIFIED, []) if r['repo'] not in sent]
    n = max([int(f.stem[3:]) for f in BATCHES.glob('in-*.json')] or [0])
    for i in range(count):
        chunk = todo[i * size:(i + 1) * size]
        if not chunk: break
        n += 1; (BATCHES/f'in-{n:02d}.json').write_text(json.dumps(chunk, indent=1, ensure_ascii=False))
        print(BATCHES/f'in-{n:02d}.json', len(chunk))


def merge():
    sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT.parent/'bot'))
    from datetime import date
    from research_records import public_link
    from merge_discovered_reviews import rust_enough
    from repo_facts import repo_key, facts
    import contributions
    qualified = {r['repo']: r for r in load(QUALIFIED, [])}
    for f in BATCHES.glob('in-*.json'):
        for r in json.loads(f.read_text()): qualified.setdefault(r['repo'], r)
    proj_path, rev_path = ROOT/'research/discovered-projects.json', ROOT/'research/discovered-reviews.json'
    projects, reviews = json.loads(proj_path.read_text()), json.loads(rev_path.read_text())
    taken = {p['id'] for p in json.loads((ROOT/'catalog.json').read_text())} | set(projects)
    taken |= {json.loads(f.read_text())['project'] for f in contributions.DIR.glob('*.json') if contributions.kind(f) == 'project'}
    have = {(p.get('github_repo') or '').lower() for p in projects.values()}
    report, added, cache = dict(rejected={}, dropped_cases=[], not_software={}), [], {}
    for repo, rec in outputs().items():
        q = qualified.get(repo)
        if not q: report['rejected'][repo] = 'not in the qualified list'; continue
        if repo.lower() in have: continue
        if rec.get('duplicate'): report.setdefault('duplicates', {})[repo] = rec['duplicate']; continue
        if rec.get('software') is not True: report['not_software'][repo] = rec.get('reason', ''); continue
        try:
            p, d, rv = rec['project'], rec['discussion'], rec['review']
            pid = p['id']
            assert re.fullmatch(r'[a-z0-9][a-z0-9.+-]{0,63}', pid), 'bad id'
            assert pid not in taken, f'id {pid} is taken'
            assert p['cat'] in CATS, f'category {p["cat"]!r}'
            assert p['name'].strip() and 0 < len(p['summary']) <= 300 and p['architecture'].strip(), 'empty field'
            assert public_link(p['upstream']), 'upstream'
            threads = {t['url']: t for t in q['threads']}
            assert d['url'] in threads and d['note'].strip(), 'discussion must cite an input thread'
            date.fromisoformat(rv['checked'])
            sources = [s for s in rv['sources'] if s.get('title') and public_link(s.get('url', ''))]
            assert rv['note'].strip() and sources, 'review needs a note and sources'
        except (KeyError, TypeError, AssertionError, ValueError) as e:
            report['rejected'][repo] = repr(e); continue
        cases = []
        for c in rv.get('cases') or []:
            url = str(c.get('url') or '')
            tree = re.match(r'^(https://github\.com/[^/]+/[^/]+)/tree/', url)
            # A component may point into the original's own tree; its facts come from the repository.
            key = repo_key(tree[1]) if tree and c.get('status') == 'component' else repo_key(url)
            if c.get('status') not in CASE_STATUS or not c.get('name') or not c.get('note') or not key:
                report['dropped_cases'].append([repo, c.get('url'), 'malformed']); continue
            if key not in cache: cache[key] = facts(key)
            fx = cache[key]
            if not fx.get('exists') or not rust_enough(fx, c['status']):
                report['dropped_cases'].append([repo, c['url'], 'missing' if not fx.get('exists') else 'not Rust enough']); continue
            cases.append(dict(name=c['name'], url=c['url'], status=c['status'], note=c['note']))
        top = threads[d['url']]
        subs = [dict(title=t['title'], url=t['url'], date=t['date']) for t in sorted(q['threads'], key=lambda t: t['date'])]
        projects[pid] = dict(id=pid, name=p['name'], cat=p['cat'], summary=p['summary'], architecture=p['architecture'],
                             upstream=p['upstream'], github_repo=repo, parts=[], cases=[],
                             discovery=dict(added=date.today().isoformat(), kind=p.get('kind') or 'Application',
                                            mention=dict(title=top['title'], url=top['target'] or f'https://github.com/{repo}'),
                                            submissions=subs, discussion=dict(title=top['title'], url=top['url'], note=d['note'].strip()),
                                            tags=[[q['language'], f'https://github.com/{repo}']]))
        reviews[pid] = dict(checked=rv['checked'], note=rv['note'].strip(), sources=sources, cases=cases)
        taken.add(pid); have.add(repo.lower()); added.append(pid)
    proj_path.write_text(json.dumps(projects, indent=2, ensure_ascii=False) + '\n')
    rev_path.write_text(json.dumps(reviews, indent=1, ensure_ascii=False))
    save(WORK/'merge-report.json', report)
    print(f'added {len(added)}; not software {len(report["not_software"])}; rejected {len(report["rejected"])}; '
          f'cases dropped {len(report["dropped_cases"])}  (report: {WORK/"merge-report.json"})')


# ------------------------------------------------------------------ stars.json for new repositories
REPO_FIELDS = """url nameWithOwner isPrivate description createdAt isArchived isFork owner { login __typename }
stargazerCount forkCount primaryLanguage { name } licenseInfo { spdxId name }
defaultBranchRef { name target { ... on Commit { committedDate history(first:1) { totalCount } } } }"""


def fill_stars():
    """Facts for every discovered original and effort that stars.json lacks (the full refresh lives elsewhere)."""
    from datetime import datetime, timezone
    sys.path.insert(0, str(ROOT))
    from repo_stats import github_repo
    target = ROOT/'stars.json'
    data = json.loads(target.read_text())
    projects = json.loads((ROOT/'research/discovered-projects.json').read_text())
    reviews = json.loads((ROOT/'research/discovered-reviews.json').read_text())
    want = {(p.get('github_repo') or '').lower() for p in projects.values()}
    want |= {github_repo(c['url']) or '' for r in reviews.values() for c in r['cases']}
    keys = sorted(k for k in want - {''} if k not in data)
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for i in range(0, len(keys), 12):
        batch = keys[i:i + 12]
        q = ' '.join(f'r{j}:repository(owner:{json.dumps(k.split("/")[0])},name:{json.dumps(k.split("/")[1])}){{{REPO_FIELDS}}}'
                     for j, k in enumerate(batch))
        r = subprocess.run(['gh', 'api', 'graphql', '-f', 'query=query {' + q + '}'], capture_output=True, text=True, timeout=65)
        rows = (json.loads(r.stdout or '{}').get('data')) or {}
        for j, k in enumerate(batch):
            v = rows.get(f'r{j}')
            if not v or v['isPrivate']: continue
            tip = (v['defaultBranchRef'] or {}).get('target') or {}
            lic = v['licenseInfo'] or {}
            data[k] = dict(url=v['url'], stars=v['stargazerCount'], checked=now, fullName=v['nameWithOwner'],
                           owner=v['owner']['login'], ownerType=v['owner']['__typename'], created=v['createdAt'],
                           description=v['description'], archived=v['isArchived'], fork=v['isFork'], forks=v['forkCount'],
                           language=(v['primaryLanguage'] or {}).get('name'),
                           license=lic.get('name') if lic.get('spdxId') == 'NOASSERTION' else lic.get('spdxId'),
                           branch=(v['defaultBranchRef'] or {}).get('name'), commits=(tip.get('history') or {}).get('totalCount'),
                           lastCommit=tip.get('committedDate'))
    target.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    print(f'added {sum(k in data for k in keys)} of {len(keys)} missing repositories to stars.json')


if __name__ == '__main__':
    cmd, args = (sys.argv[1:] or ['qualify'])[0], sys.argv[2:]
    if cmd == 'harvest': harvest(int(args[args.index('--min-stars') + 1]) if '--min-stars' in args else 5000)
    elif cmd == 'social': social(int(args[0]) if args else None)
    elif cmd == 'qualify': qualify()
    elif cmd == 'batches': batches(int(args[0]), int(args[1]) if len(args) > 1 else 25)
    elif cmd == 'merge': merge()
    elif cmd == 'stars': fill_stars()
    else: sys.exit(__doc__)
