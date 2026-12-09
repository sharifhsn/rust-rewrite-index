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

def upstream_repos():
    return dict(line.strip().lower().split() for line in (ROOT/'upstream-repos.txt').read_text().splitlines() if line.strip())
