"""Recognize GitHub repo URLs; keep a reference to the exact upstream mapping used."""
from urllib.parse import urlsplit
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def github_repo(url):
    p=urlsplit(url)
    if p.hostname not in ('github.com','www.github.com'):return None
    path=p.path.strip('/').split('/')
    if len(path)<2 or path[0].lower() in {'orgs','users','topics','sponsors','marketplace','features','search','settings','login','apps','issues','pulls','collections'}:return None
    repo='/'.join(path[:2]).removesuffix('.git')
    return repo.lower() if re.fullmatch(r'[A-Za-z0-9][\w.-]*/[A-Za-z0-9_.+-]+',repo) else None

# Kept identical to bot/repo_facts.py: the merger keys its facts with that copy.
REPO_URL=re.compile(r'^https://([a-z0-9.-]+\.[a-z]{2,})(?::443)?/((?:[A-Za-z0-9_.~+-]+/)*[A-Za-z0-9_.~+-]+?)(?:\.git)?/?$')
def repo_key(url):
    """'owner/repo' for GitHub, 'host/path' for any other Git host, or None for a link that isn't a repository."""
    m=REPO_URL.match(str(url or '').strip())
    if not m:return None
    host,path=m[1].lower(),m[2]
    if host in ('github.com','www.github.com'):
        return path if path.count('/')==1 else None
    return f'{host}/{path}'

def upstream_repos():
    return dict(line.strip().lower().split() for line in (ROOT/'upstream-repos.txt').read_text().splitlines() if line.strip())
