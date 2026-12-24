"""Check all published local paths and source-backed status relationships."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote,urlsplit,parse_qs
root=Path(__file__).resolve().parent/'dist'
projects=json.loads((root/'catalog.json').read_text())
class Links(HTMLParser):
    def handle_starttag(self,tag,attrs):
        for key,value in attrs:
            if key in ('src','href') and value and value.startswith('/'):
                dest=root/unquote(urlsplit(value).path).lstrip('/')
                assert dest.exists(),(file,value)
                if dest.is_dir():assert (dest/'index.html').is_file(),(file,value)
for file in root.rglob('*.html'):
    Links().feed(file.read_text())
assert len({p['id'] for p in projects})==len(projects)
assert len(list((root/'projects').glob('*/index.html')))==len(projects)
for p in projects:
    assert bool(p['cases'])==(p['status'] not in ('research','searched','unassessed'))
    assert all(c['checked'] and c['url'].startswith('https://') for c in p['cases'])
    assert p['upstream'] or p.get('source')
    assert p['architecture'] or p.get('layout') or p['parts'] or p.get('contributor') or p.get('contributed')  # contributed projects carry no source scan
print('Passed all local paths and project record checks.',len(projects),'projects.')
# The Software Map is not linked from this site (Sharif, Dec 8).
assert not any('software-map.pages.dev' in f.read_text() for f in root.rglob('*.html'))
print('Verified no Software Map links.')
# Browser-cache compatibility: HTML must point to the JS/CSS for this release.
import hashlib,re
home=(root/'index.html').read_text()
for name in ('style.css','directory.js','repo-preview.js','report.js'):
    content=(root/name).read_bytes()
    base=Path(name)
    url=f"/assets/{base.stem}.{hashlib.sha256(content).hexdigest()[:16]}{base.suffix}"
    assert '"'+url+'"' in home,name
    assert (root/url.lstrip('/')).read_bytes()==content,name
    assert f'="{"/"+name}"' not in home,name
report=(root/'report-index.json').read_bytes()
assert '/report-index.json?v='+hashlib.sha256(report).hexdigest()[:16] in home
repos=json.loads((root/'repo-previews.json').read_text())
by_full_name={repo['fullName'].lower():repo for repo in repos.values()}
for item in json.loads(report):
    for old,new in item.get('aliases',{}).items():
        assert repos[old]['fullName'].lower()==new and old!=new
        assert new==item.get('g') or new in [c[0] for c in item.get('c',[])]
    for key,*facts in [[item.get('g'),*item.get('r',[])],*item.get('c',[])]:
        repo=repos.get(key) or by_full_name.get(key)
        if repo:
            assert facts==[repo['stars'],repo.get('language'),(repo.get('lastCommit') or '')[:10],int(bool(repo.get('archived')))],key
        else:
            assert not facts,key
payload=(root/'directory-data.json').read_bytes()
data_url=re.search(r'data-directory="([^"]+)"',home)[1]
assert data_url=='/directory-data.json?v='+hashlib.sha256(payload).hexdigest()[:16]
assert f'<link rel="preload" href="{data_url}" as="fetch"' in home
data=json.loads(payload)
by_id={p['id']:p for p in projects}
for row in data['rows']:
    # The badge, popup and optional attempt count all describe this status.
    key=(row['id'],row['scope'])
    cases=[c for c in by_id[row['id']]['cases'] if c['status']==row['scope']]
    assert row['attempts']==len(cases),key
    assert bool(row['effort'])==bool(cases),key
    if cases:
        effort=row['effort']
        assert effort['url']==cases[0]['url'],key
        assert sorted(o['url'] for o in effort['others'])==sorted(c['url'] for c in cases[1:]),key
    for peer in ([row['effort']] if row['effort'] else []):
        check=peer.get('coverage')
        if check:
            assert check['brief'] and check['gap'],row['id']
            assert f'id="{check["anchor"]}"' in (root/'projects'/row['id']/'index.html').read_text()
assert len(data['rows'])==sum(max(1,len({c['status'] for c in p['cases']})) for p in projects)
assert len({(row['id'],row['scope']) for row in data['rows']})==len(data['rows'])
assert len({(row['id'],row['anchor']) for row in data['rows']})==len(data['rows'])
assert not any('Coverage spot check' in f.read_text() for f in (root/'projects').rglob('index.html'))
print('Verified versioned UI assets; no coverage spot checks shown.')
