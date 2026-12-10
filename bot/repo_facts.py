"""Facts about a public Git repository on any host, for the contribution checks.

GitHub is read through the `gh` CLI. Any other host is read with git itself: `git ls-remote`
proves the repository is public, and a blobless, depth-1 clone lists its files without
downloading their contents. GitLab and Gitea/Forgejo hosts are also asked, best effort,
whether the repository is archived.

Owner-only (bot/): the merger imports this outside its sandbox.
"""
import ipaddress, json, os, re, socket, subprocess, tempfile, urllib.parse, urllib.request
from pathlib import Path

REPO_URL = re.compile(r'^https://([a-z0-9.-]+\.[a-z]{2,})(?::443)?/((?:[A-Za-z0-9_.~+-]+/)*[A-Za-z0-9_.~+-]+?)(?:\.git)?/?$')
GITHUB = {'github.com', 'www.github.com'}
EXT = {'.rs': 'Rust', '.c': 'C', '.h': 'C', '.cc': 'C++', '.cpp': 'C++', '.cxx': 'C++', '.hpp': 'C++', '.hh': 'C++',
       '.go': 'Go', '.py': 'Python', '.js': 'JavaScript', '.mjs': 'JavaScript', '.ts': 'TypeScript', '.tsx': 'TypeScript',
       '.java': 'Java', '.kt': 'Kotlin', '.scala': 'Scala', '.rb': 'Ruby', '.php': 'PHP', '.cs': 'C#', '.swift': 'Swift',
       '.m': 'Objective-C', '.zig': 'Zig', '.nim': 'Nim', '.hs': 'Haskell', '.ml': 'OCaml', '.ex': 'Elixir', '.erl': 'Erlang',
       '.lua': 'Lua', '.pl': 'Perl', '.pm': 'Perl', '.sh': 'Shell', '.d': 'D', '.dart': 'Dart', '.vala': 'Vala',
       '.f90': 'Fortran', '.adb': 'Ada', '.ads': 'Ada', '.pas': 'Pascal', '.clj': 'Clojure', '.cr': 'Crystal', '.v': 'V'}


def repo_key(url):
    """'owner/repo' for GitHub, 'host/path' for any other host, or None for a link that isn't a repository."""
    m = REPO_URL.match(str(url or '').strip())
    if not m: return None
    host, path = m[1].lower(), m[2]
    if host in GITHUB:
        parts = path.split('/')
        return '/'.join(parts) if len(parts) == 2 else None
    return f'{host}/{path}'


def _public_host(host):
    """True when every address the host resolves to is on the public internet."""
    if host in ('localhost',) or host.endswith(('.local', '.internal', '.lan', '.home', '.localhost')): return False
    try: infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError: return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None


def _json(url):
    try:
        with urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(url, headers={'User-Agent': 'riir-checks'}), timeout=15) as r:
            return json.loads(r.read(1_000_000))
    except Exception: return None


def _archived(host, path):
    """Archived flag from a GitLab or Gitea/Forgejo API, or False when neither answers."""
    for api in (f'https://{host}/api/v4/projects/{urllib.parse.quote(path, safe="")}', f'https://{host}/api/v1/repos/{path}'):
        meta = _json(api)
        if isinstance(meta, dict) and 'archived' in meta: return bool(meta['archived'])
    return False


def _git(args, tmp, timeout):
    env = dict(PATH='/usr/bin:/bin', HOME=tmp, LANG='C.UTF-8', GIT_TERMINAL_PROMPT='0', GIT_ASKPASS='/bin/false',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', SSH_ASKPASS='/bin/false')
    safe = ['-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always', '-c', 'http.followRedirects=false',
            '-c', 'core.hooksPath=/dev/null', '-c', 'credential.helper=']
    try: return subprocess.run(['git', *safe, *args], capture_output=True, text=True, timeout=timeout, env=env, cwd=tmp)
    except subprocess.TimeoutExpired: return None


def _source_share(files):
    counts = {}
    for f in files:
        lang = EXT.get(Path(f).suffix.lower())
        if lang and '/vendor/' not in f'/{f}' and '/third_party/' not in f'/{f}': counts[lang] = counts.get(lang, 0) + 1
    total = sum(counts.values())
    return (max(counts, key=counts.get) if counts else None), (counts.get('Rust', 0) / total if total else 0.0)


def git_facts(key):
    host, path = key.split('/', 1)
    if not _public_host(host): return {'exists': False}
    with tempfile.TemporaryDirectory(prefix='riir-facts-') as tmp:
        url = None
        for candidate in (f'https://{host}/{path}', f'https://{host}/{path}.git'):
            r = _git(['ls-remote', '--symref', candidate, 'HEAD'], tmp, 30)
            if r and r.returncode == 0 and r.stdout.strip(): url = candidate; break
        if not url: return {'exists': False}
        r = _git(['clone', '--quiet', '--bare', '--depth', '1', '--filter=blob:none', '--no-tags', url, 'repo'], tmp, 120)
        if not r or r.returncode: return {'exists': False}
        r = _git(['-C', 'repo', 'ls-tree', '-r', '--name-only', 'HEAD'], tmp, 60)
        files = r.stdout.splitlines() if r and r.returncode == 0 else []
    language, share = _source_share(files)
    return {'exists': True, 'full_name': key, 'language': language, 'rust_share': round(share, 3),
            'root_cargo': 'Cargo.toml' in files, 'archived': _archived(host, path), 'measure': 'files'}


def _gh(path):
    r = subprocess.run(['gh', 'api', path], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr.strip())
    return json.loads(r.stdout) if r.stdout.strip() else None


def github_facts(repo, gh=_gh):
    try: meta = gh(f'repos/{repo}')
    except RuntimeError: return {'exists': False}
    if not meta or meta.get('private'): return {'exists': False}
    full = meta['full_name']
    try: langs = gh(f'repos/{full}/languages') or {}
    except RuntimeError: langs = {}
    try: root = gh(f'repos/{full}/contents') or []
    except RuntimeError: root = []
    share = langs.get('Rust', 0) / max(1, sum(langs.values()))
    return {'exists': True, 'full_name': full, 'language': meta.get('language'), 'rust_share': round(share, 3),
            'root_cargo': any(isinstance(f, dict) and f.get('name') == 'Cargo.toml' for f in root),
            'archived': bool(meta.get('archived'))}


def facts(key, gh=_gh):
    """Facts for a key from repo_key: on GitHub through gh, elsewhere through git.
    GitHub owners can't contain a dot, so a key whose first part has one names a host."""
    return git_facts(key) if '.' in key.split('/')[0] else github_facts(key, gh)
