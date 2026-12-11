"""List catalog projects without icons, ordered by original repository stars.

Run after build.py. Use this to prioritize verified project marks; an absent mark
is never replaced by an unrelated generic icon.
"""
import json
from pathlib import Path
from repo_stats import github_repo, upstream_repos

root=Path(__file__).resolve().parent
projects=json.loads((root/'dist/catalog.json').read_text())
icons=json.loads((root/'icons.json').read_text())
stars=json.loads((root/'stars.json').read_text())
originals=upstream_repos()
def rank(p):
    key=github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or originals.get(p['id'])
    return stars.get(key,{}).get('stars',0)
missing=sorted((p for p in projects if p['id'] not in icons),key=lambda p:(-rank(p),p['id']))
for p in missing:
    print(f"{rank(p):>8}  {p['id']}  {p['upstream']}")
print(f'{len(missing)} missing of {len(projects)} projects')
