"""Render the complete, static Cloudflare Pages site from its checked-in catalog."""
from discovery import load_projects
from research_records import apply_reviews, STATUS_ORDER
import contributions as contrib
from report_links import report_links
from wording import plain_html, plain_data
from attempt_records import ledger, apply_rankings, include_candidates
from ownership import confirmations, url_key
from datetime import date
from html import escape
from repo_stats import github_repo, upstream_repos
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse
import hashlib, json, shutil
from xml.sax.saxutils import escape as xml
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'dist'
OUT.mkdir(exist_ok=True)
BASE='https://riir.sharifhsn.dev'
DATE='November 29, 2026'
labels=dict(ported='Upstream port',implementation='Reimplementation',underway='Partial rewrite',component='Rust component',alternative='Rust alternative',native='Rust-native',research='Research needed')
definitions=dict(ported='The original project shipped a migration of its core implementation to Rust.',implementation='A separate Rust implementation targets an original interface, protocol or file format. Each record spells out the scope.',underway='A Rust effort targets the original system and has identifiable compatibility work remaining.',component='Rust covers a subsystem or a particular interface of the original project.',alternative='A Rust project serves a similar use case with its own interface or behavior.',native='The project was built in Rust and offers an example of a working system.',research='The index has yet to document a Rust effort for this project. An independent effort may already exist.')
ps=load_projects()
queue_size,reviewed_count=apply_reviews(ps)
if not any(p['status']=='research' for p in ps):
    labels.pop('research')
    definitions.pop('research')
labels['searched']='No attempt found'
definitions['searched']='A dated search found no verified Rust rewrite in the listed sources. A newly found effort can change this result.'
icons_file=ROOT/'icons.json'
marks=json.loads(icons_file.read_text()) if icons_file.exists() else {}
byid={p['id']:p for p in ps}
stars=json.loads((ROOT/'stars.json').read_text())
original_repos=upstream_repos()
effort_repos=json.loads((ROOT/'effort-repos.json').read_text())
audits=ledger('headlines.json')
include_candidates(ps,audits)
credits=contrib.apply_contributions(ps)
# bot/intake.py enrich() stores the public provenance of approved issues
# under site/research/reports/<issue>.json. Only construct links to GitHub
# using the actual effort repository, never an arbitrary submitted URL.
reports={}
for report in (ROOT/'research'/'reports').glob('*.json'):
    try:
        ref=json.loads(report.read_text())
    except (ValueError,OSError):
        continue
    if isinstance(ref,dict) and isinstance(ref.get('project'),str) and isinstance(ref.get('url'),str):
        reports[(ref['project'],ref['url'].lower())]=ref

if any(p['status']=='unassessed' for p in ps):
    labels['unassessed']='Awaiting Rust assessment'
    definitions['unassessed']='This project meets the discovery criterion; its Rust relationship has yet to be assessed.'
apply_rankings(ps,audits,stars,effort_repos,{})
byid={p['id']:p for p in ps}
lanes={'ported':'green','implementation':'green','native':'green','underway':'yellow','component':'blue','alternative':'blue','searched':'red','research':'gray','unassessed':'unassessed'}
lane_labels={'next':'Next projects','hot':'Hot','yellow':'Partial rewrite','red':'No attempt found','blue':'Alternatives & components','green':'Rust implemented','all':'All rows'}
language_tags=json.loads((ROOT/'language-tags.json').read_text())
language_marks=json.loads((ROOT/'language-marks.json').read_text())
survey=json.loads((ROOT/'survey.json').read_text())
def esc(v):return escape(str(v),quote=True)
def path(p):return '/projects/'+quote(p['id'])+'/'
def link(url,title):return f'<a href="{esc(url)}">{esc(title)}</a>'
def project_link(p, url=None):
    art=f'<img src="/icons/{esc(quote(p["id"]))}.png" alt="" width="22" height="22" decoding="async">' if p['id'] in marks else ''
    return f'<a class="projectlink" href="{esc(url or path(p))}"><span class="markslot" aria-hidden="true">{art}</span><span>{esc(p["name"])}</span></a>'
def filt(**kw):return '/?'+urlencode(kw)+'#directory'
def tag(st):return f'<span class="tag s-{st}">{esc(labels[st])}</span>'
def put(route,content):
    dest=OUT/route
    dest.parent.mkdir(parents=True,exist_ok=True)
    encoded=content.encode('utf-8')
    if not dest.exists() or dest.read_bytes()!=encoded:
        dest.write_bytes(encoded)
def ui_asset(name):
    content=(ROOT/'public'/name).read_bytes()
    suffix=hashlib.sha256(content).hexdigest()[:16]
    path=Path(name)
    dest=OUT/'assets'/f'{path.stem}.{suffix}{path.suffix}'
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():dest.write_bytes(content)
    if '/' not in name:
        legacy=OUT/name
        if not legacy.exists() or legacy.read_bytes()!=content:legacy.write_bytes(content)
    return '/assets/'+dest.name
css_url=ui_asset('style.css')
js_url=ui_asset('directory.js')
preview_url=ui_asset('repo-preview.js')
report_url=ui_asset('report.js')
verified_owners=confirmations()
primer_url=ui_asset('vendor/primer/popover.css')
preview_data=json.dumps(stars,separators=(',',':'),ensure_ascii=False)
put('repo-previews.json',preview_data)
preview_version=hashlib.sha256(preview_data.encode()).hexdigest()[:16]
def report_index():
    # Keep the key and star count at their existing positions for the report bot.
    by_full_name={repo['fullName'].lower():repo for repo in stars.values()}
    def facts(key):
        repo=stars.get(key) or by_full_name.get(key)
        if not repo:return []
        return [repo['stars'],repo.get('language'),(repo.get('lastCommit') or '')[:10],int(bool(repo.get('archived')))]
    def canonical(key):
        return stars[key]['fullName'].lower() if key in stars else key
    out=[]
    for p in ps:
        original=github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or original_repos.get(p['id']) or ''
        keys=sorted({github_repo(c['url']) or effort_repos.get(c['url']) or c['url'].rstrip('/').lower() for c in p['cases']})
        aliases={k:canonical(k) for k in [original,*keys] if k and canonical(k)!=k}
        keys=[[k,*facts(k)] for k in sorted({canonical(k) for k in keys})]
        row=dict(i=p['id'],n=p['name'])
        if aliases:row['aliases']=aliases
        if original:
            row['g']=canonical(original)
            if facts(row['g']):row['r']=facts(row['g'])
        if p['upstream']:row['u']=p['upstream']
        if keys:row['c']=keys
        if p['id'] in marks:row['m']=1
        out.append(row)
    return json.dumps(out,ensure_ascii=False,separators=(',',':'))
REPORT_API='https://feedback.sharifhsn.dev'
report_data=report_index()
put('report-index.json',report_data)
report_version=hashlib.sha256(report_data.encode()).hexdigest()[:16]
def report_script():
    return f'<script src="{report_url}" data-index="/report-index.json?v={report_version}" data-api="{REPORT_API}" data-pr="{esc(contrib.new_file_url("PROJECT-ID"))}" defer></script>'
def preview_script():
    return f'<script src="{preview_url}" data-preview-url="/repo-previews.json?v={preview_version}" defer></script>'
def attempt_anchor(case):
    identity=case['url']+'\n'+case['name']
    return 'attempt-'+hashlib.sha256(identity.encode()).hexdigest()[:14]
def owner_badge(owner,dest):
    if not owner:return ''
    title='Verified upstream effort · '+owner['maintainer']+'. '+owner['note']
    return f'<a class="owner-badge" data-owned="{esc(owner["maintainer"])}" data-note="{esc(owner["note"])}" title="{esc(title)}" aria-label="{esc(title)}" href="{esc(dest)}"><span aria-hidden="true"></span></a>'
MONTH=('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')
def short_date(iso):
    y,m,d=iso[:10].split('-');return f'{MONTH[int(m)-1]} {int(d)}, {y}'
HOSTS={'github.com':'GitHub','gitlab.com':'GitLab','codeberg.org':'Codeberg','tangled.org':'Tangled','docs.rs':'docs.rs','crates.io':'crates.io','sr.ht':'SourceHut','git.sr.ht':'SourceHut','bitbucket.org':'Bitbucket'}
def source_link(url,key):
    info=stars.get(key)
    if info:
        return f'<a class="source-link" href="{esc(url)}" aria-label="GitHub repository, {info["stars"]:,} stars"><img src="/vendor/octicons/mark-github.svg" width="16" height="16" alt="">★ {compact_count(info["stars"])}</a>'
    host=(urlparse(url).hostname or '').removeprefix('www.')
    name=HOSTS.get(host) or ('GitLab' if host.startswith('gitlab.') else host)
    return f'<a class="source-link" href="{esc(url)}">{esc(name)}</a>'
def repo_facts(key,note='',full=False,stars_shown=False):
    info=stars.get(key)
    if not info or not info.get('created'):return ''
    desc=(info.get('description') or '').strip()
    out=f'<p class="repo-desc">{esc(desc)}</p>' if desc and not note.strip() else ''
    bits=[] if stars_shown else [f'★ {info["stars"]:,}']
    if full and isinstance(info.get('forks'),int):bits.append(f'{info["forks"]:,} forks')
    if isinstance(info.get('commits'),int):bits.append(f'{info["commits"]:,} commits')
    bits+=[x for x in (info.get('language'),info.get('license')) if x]
    if full:bits.append('created '+short_date(info['created']))
    if info.get('lastCommit'):bits.append('last commit '+short_date(info['lastCommit']))
    if info.get('archived'):bits.append('archived')
    return out+'<p class="repo-facts">'+' · '.join(esc(b) for b in bits)+'</p>'
def repo_button(key):
    if key not in stars:return ''
    return f'<button class="repo-toggle" type="button" data-repo="{esc(key)}" aria-expanded="false" aria-label="Preview {esc(stars[key]["fullName"])}"><img src="/vendor/octicons/repo.svg" width="14" height="14" alt=""> Preview</button>'
PET='<script src="https://sharifhsn.dev/static/site-pet/site-pet.js?v=2" data-site="riir" data-name="Rust Rewrite Index" data-pet="fox" defer></script>'
def brand(pet=False):
    dot='<button type="button" class="brand-dot" data-site-pet-dot>.</button>' if pet else '<span class="brand-dot">.</span>'
    return f'<span class="brand"><a class="brand-name" href="/"><img src="/mark.png" width="34" height="34" alt="">Rust Rewrite Index</a>{dot}<a class="brand-host" href="https://sharifhsn.dev/">sharifhsn.dev</a></span>'
def page(route,title,desc,content,active=''):
    menu=[('/','Leaderboard'),('/scoreboard/','By category'),('/statistics/','Statistics'),('/contribute/','Contribute')]
    nav=''.join(f'<a href="{k}"'+(' aria-current="page"' if v==active else '')+f'>{v}</a>' for k,v in menu)
    has_preview=route=='index.html' or route.startswith('projects/')
    popover_styles=f'<link rel="stylesheet" href="{primer_url}">' if has_preview else ''
    script=preview_script() if has_preview else ''
    if has_preview or route=='contribute/index.html':script+=report_script()
    canonical=BASE+('/'+route.removesuffix('index.html'))
    write=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{esc(canonical)}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{esc(canonical)}"><meta property="og:image" content="{BASE}/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Rust Rewrite Index: how many well-known projects still have no Rust rewrite"><meta property="og:video" content="{BASE}/og/card.mp4"><meta property="og:video:secure_url" content="{BASE}/og/card.mp4"><meta property="og:video:type" content="video/mp4"><meta property="og:video:width" content="1200"><meta property="og:video:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="twitter:image" content="{BASE}/og.png"><meta name="theme-color" content="#f7f8f4"><link rel="icon" href="/mark.png"><link rel="apple-touch-icon" sizes="180x180" href="/og/icon-180.png">{popover_styles}<link rel="stylesheet" href="{css_url}"></head><body><a class="screen skip" href="#main">Skip to content</a><header><div class="wrap head">{brand(True)}<nav aria-label="Main">{nav}</nav></div></header><main class="wrap" id="main">{content}</main><footer><div class="wrap foot">{brand()}<nav>{link('/all/','Full list')}</nav></div></footer>{script}{PET}</body></html>'''
    put(route,plain_html(write))
def titleblock(kicker,title,summary):
    return f'<div class="pagehead"><h1>{esc(title)}</h1>'+(f'<p>{esc(summary)}</p>' if summary else '')+'</div>'
cats=sorted({p['cat'] for p in ps})
cases=[c for p in ps for c in p['cases']]
work={}
for p in ps:
    for c in p['cases']:
        for item in c['issues']:
            work.setdefault(item['url'],(p,c,item))
wins=[p for p in ps if p['status'] in ('ported','implementation')]
summary='Documented Rust ports, partial rewrites and alternatives across applications, infrastructure and libraries.'
remaining=queue_size-reviewed_count
stats=[(len(ps),'projects',filt(lane='all')),(len(wins),'ports & reimplementations',filt(status='wins')),(sum(p['status']=='searched' for p in ps),'no attempt found',filt(lane='red'))]
statbox='<div class="tally">'+''.join(f'<a href="{u}"><strong>{n}</strong> {esc(t)}</a>' for n,t,u in stats)+'</div>'
def option(k,v,selected=False):
    attr=' selected' if selected else ''
    return f'<option value="{esc(k)}"{attr}>{esc(v)}</option>'
priority=['fish','coreutils','sudo','linux','git','sqlite3','tor','openssl','runc','postgresql-17','qemu','rsync','librsvg','systemd','glibc','kubernetes','gcc-14','llvm-toolchain-19','openssh','nginx','openzfs','freebsd','ntpsec','yara','gzip']
priority_index={k:i for i,k in enumerate(priority)}
ranks={st:i for i,st in enumerate(STATUS_ORDER+['searched','unassessed','research'])}
ordered=sorted(ps,key=lambda p:(ranks[p['status']],priority_index.get(p['id'],999),p['name'].casefold()))
rows=[]
for p in ordered:
    original=github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or original_repos.get(p['id'])
    original_url=(stars.get(original) or {}).get('url') or p['upstream'] or p.get('source') or path(p)
    tags=language_tags.get(p['id']) or p.get('discovery',{}).get('tags',[])
    grouped={}
    for rank,case in enumerate(p['cases'],1):
        grouped.setdefault(case['status'],[]).append((rank,case))
    for group in (grouped.values() if grouped else [[(1,None)]]):
        rank,case=group[0]
        status=case['status'] if case else p['status']
        effort=None
        if case:
            repo=github_repo(case['url']) or effort_repos.get(case['url'])
            owner=verified_owners.get((p['id'],url_key(case['url'])))
            effort=dict(name=case['name'],url=case['url'],updated=case['updated'],coverage=None,
                        repo=repo if repo in stars else None,owner=owner)
            others=[]
            for _,other in group[1:]:
                key=github_repo(other['url']) or effort_repos.get(other['url'])
                others.append(dict(name=other['name'],url=other['url'],repo=key if key in stars else None))
            others.sort(key=lambda o:-stars.get(o['repo'],{}).get('stars',-1))
            effort['others']=others
        anchor=attempt_anchor(case) if case else 'attempts'
        terms=[p['id'],p['name'],p['cat'],p['summary']]+[item['name'] for _,item in group if item]+[name for name,_ in tags]
        rows.append(dict(audited=bool(p.get('headline_review')),measured=bool(effort and effort['coverage']),
                         attempts=len(group) if case else 0,scope=status,rank=rank,anchor=anchor,tags=tags,id=p['id'],
                         name=p['name'],cat=p['cat'],ai=p['cat'].casefold() in {'ai & machine learning','machine learning'},lane=lanes[status],icon=p['id'] in marks,
                         reviewed=bool(p.get('review')),original=original if original in stars else None,
                         upstream=original_url,effort=effort,terms=' '.join(terms).lower()))
def compact_count(n):
    for size,suffix in ((1_000_000,'m'),(1_000,'k')):
        if n>=size or (size==1_000_000 and n>=999_500):
            digits=1 if n<10*size else 0
            unit=size//10 if digits else size
            rounded=(n+unit//2)//unit
            value=f'{rounded//10}.{rounded%10}'.removesuffix('.0') if digits else str(rounded)
            return value+suffix
    return str(n)

def tag_cell(tags):
    chips=[]
    for name,source in tags:
        slug=language_marks.get(name)
        mark=f'<img src="/languages/{esc(slug)}.svg" alt="" width="17" height="17">' if slug else ''
        chips.append(f'<button type="button" class="langtag" data-lang="{esc(name)}" title="Filter by {esc(name)} · {esc(source)}" aria-pressed="false">{mark}<span>{esc(name)}</span></button>')
    return '<td><div class="languages">'+''.join(chips)+'</div></td>'
def starlink(repo):
    if repo not in stars:return ''
    info=stars[repo]
    title=f"{repo} · {info['stars']:,} GitHub stars · checked {info['checked'][:10]}"
    return f'<a class="starcount" href="{esc(info["url"])}/stargazers" title="{esc(title)}" aria-label="{esc(title)}">★{compact_count(info["stars"])}</a>'
def more_button(effort):
    others=effort.get('others') or []
    if not others:return ''
    names=', '.join(o['name'] for o in others)
    data=esc(json.dumps(others,separators=(',',':'),ensure_ascii=False))
    return f'<button type="button" class="more-alts" data-alts="{data}" aria-expanded="false" aria-label="{len(others)} more: {esc(names)}">+{len(others)}</button>'
def rowlink(p):return f'<a class="rowlink" href="{path(p)}" aria-label="{esc(p["name"])} page"></a>'
def tablerow(p,number):
    st=p['scope']
    effort=p['effort']
    effort_html=link(effort['url'],effort['name'])+owner_badge(effort['owner'],path(p)+'#owner-'+p['anchor'])+starlink(effort['repo'])+more_button(effort) if effort else '—'
    compact=f'<small class="compact-effort">{effort_html}</small>' if effort else ''
    details=''
    state=f'<a class="record-link" href="{path(p)}#{p["anchor"]}" aria-label="{esc(p["name"])} research record">{tag(st)}</a>'
    if st=='searched':details+=f'<a class="claim-link" href="{path(p)}#contribute" aria-label="Add a Rust rewrite of {esc(p["name"])}">Add rewrite</a>'
    return f'<tr class="rowlinked"><td class="rownum">{number}</td><td><div class="project-cell">{project_link(p,p["upstream"])}{starlink(p["original"])}</div>{compact}{rowlink(p)}</td><td>{effort_html}</td><td>{state}{details}</td><td>{esc(p["cat"])}</td>{tag_cell(p["tags"])}</tr>'
# A project may have several partial rewrites. Each qualifying release gets
# its own Hot row without changing the ordinary one-row-per-status directory.
hot_releases = json.loads((ROOT/'hot-releases.json').read_text())
partial_rows = {row['id']: row for row in rows if row['scope'] == 'underway'}
hot_rows = []
for project in ordered:
    for case in project['cases']:
        if case['status'] != 'underway' or case.get('archived'):
            continue
        repo = github_repo(case['url']) or effort_repos.get(case['url'])
        release = hot_releases.get(repo)
        if not release:
            continue
        popular_post = release.get('post') and release.get('likes', 0) >= 100
        rising = release.get('stars', 0) >= 100 and 0 <= (
            date.fromisoformat(release['observed']) - date.fromisoformat(release['created'])
        ).days < 90
        if not popular_post and not rising:
            continue
        base = 'https://github.com/' + release.get('repo', repo)
        hot = dict(release, url=base + '/releases/tag/' + quote(release['version']))
        if rising:
            hot['stargazers'] = base + '/stargazers'
        row = partial_rows[project['id']]
        effort = dict(name=case['name'], url=case['url'], updated=case['updated'], repo=repo,
                      owner=verified_owners.get((project['id'],url_key(case['url']))))
        terms = ' '.join([project['name'], project['id'], project['cat'], case['name'], repo,
                          *[tag[0] for tag in row['tags']]]).lower()
        hot_rows.append(dict(row, effort=effort, terms=terms, anchor=attempt_anchor(case), hot=hot))

visible_rows=[r for r in rows if not r['ai']]
counts={lane:sum(row['lane']==lane for row in visible_rows) for lane in ('green','yellow','blue','red')}
default_rows=sorted((r for r in visible_rows if r['lane'] in ('yellow','red')),
                    key=lambda r:-stars.get(r['original'],{}).get('stars',-1))
counts.update(next=len(default_rows),all=len(visible_rows))
def lane_button(lane):
    if lane == 'hot':
        return f'<a class="lane lane-hot" data-lane="hot" href="{filt(lane=lane)}" hidden>Hot <span></span></a>'
    current=' aria-current="true"' if lane=='next' else ''
    return f'<a class="lane lane-{lane}" data-lane="{lane}"{current} href="{filt(lane=lane)}">{esc(lane_labels[lane])} <span>{counts[lane]}</span></a>'
quick='<nav class="work-filters" aria-label="Filter by rewrite progress">'+''.join(lane_button(lane) for lane in lane_labels)+'</nav>'
quick += '<p id="hot-info" hidden>Partial rewrites released in the past 90 days with 100+ likes on X or 100+ GitHub stars in the repository’s first 90 days.</p>'
hero=f'<div class="boardhead"><div><h1>Leaderboard</h1>{statbox}</div><a class="cta" href="/contribute/#report" data-report>Report a Rust effort</a></div>'
extra_columns={'rustUpdated':('Rust last updated','latest first','oldest first'),'originalUpdated':('Original last updated','latest first','oldest first'),'attempts':('Attempt count','most first','fewest first'),'rustCommits':('Rust commits','most first','fewest first')}
def choices(attr,items):
    return ''.join(f'<label><input type="checkbox" {attr} value="{esc(key)}"> {esc(title)}</label>' for key,title in items)
all_languages=sorted({name for row in rows for name,_ in row['tags']},key=str.casefold)
language_menu='<details class="table-menu" id="lang-menu"><summary>Languages</summary><fieldset><legend>Match any selected language</legend>'+choices('data-language',[(x,x) for x in all_languages])+'</fieldset></details>'
column_menu='<details class="table-menu" id="column-menu"><summary>Columns</summary><fieldset><legend>Show additional columns</legend>'+choices('data-column',[(key,v[0]) for key,v in extra_columns.items()])+'</fieldset></details>'
extra_sorts=''.join(option(key+'-'+direction,spec[0]+' · '+caption) for key,spec in extra_columns.items() for direction,caption in [('desc',spec[1]),('asc',spec[2])])
extra_headers=''.join(f'<th hidden scope="col" data-extra="{key}"><button class="sort-head" data-sort-by="{key}">{esc(v[0])} <span aria-hidden="true">↕</span></button></th>' for key,v in extra_columns.items())
directory=f'''<section class="dir" id="directory">{quick}<form class="filterbar" role="search" onsubmit="return false"><label class="search"><span class="screen">Search projects or Rust efforts</span><input type="search" id="query" placeholder="Search" autocomplete="off"><kbd aria-hidden="true">/</kbd></label><label class="select"><span class="screen">Category</span><select id="category">{option('','All categories')}{''.join(option(c,c) for c in cats)}</select></label><label class="select"><span class="screen">Rewrite status</span><select id="status">{option('','All statuses')}{option('wins','Ports and reimplementations')}{''.join(option(k,v) for k,v in labels.items())}</select></label><label class="select sort-picker"><span class="screen">Sort projects</span><select id="sort">{option('release-desc','Hot · newest release')}{option('index','Index order')}{option('original-desc','Original stars · most first',True)}{option('original-asc','Original stars · fewest first')}{option('rust-desc','Rust stars · most first')}{option('rust-asc','Rust stars · fewest first')}{extra_sorts}</select></label></form>
<div class="table-tools">{language_menu}{column_menu}<label class="include-ai"><input type="checkbox" id="include-ai"> Include AI related</label><span id="language-chips" aria-live="polite"></span></div><div class="listinfo"><span id="result" aria-live="polite">1–{min(30,len(default_rows))} of {len(default_rows)}</span><button id="clear" hidden>Clear filters</button></div>
<div class="table-scroll"><table class="directory"><thead><tr><th scope="col" class="rownum">#</th><th scope="col"><button type="button" class="sort-head" data-sort-by="original" aria-label="Sort by original project stars">Original project <span aria-hidden="true">↕</span></button></th><th scope="col"><button type="button" class="sort-head" data-sort-by="rust" aria-label="Sort by Rust effort stars">Rust effort <span aria-hidden="true">↕</span></button></th><th scope="col">Status</th><th scope="col">Category</th><th scope="col">Tags</th>{extra_headers}</tr></thead><tbody id="rows">{''.join(tablerow(r,n) for n,r in enumerate(default_rows[:30],1))}</tbody></table></div><p id="empty" class="empty" hidden>No matches</p><div class="pager"><a href="/all/">Full list</a><button id="previous" disabled>Previous</button><span id="page"></span><button id="next">Next</button></div><noscript>{link('/all/','Full list')}</noscript></section>'''
star_counts={key:{'url':v['url'],'stars':v['stars'],'checked':v['checked'],'short':compact_count(v['stars']),'updated':(v.get('lastCommit') or '')[:10],'commits':v.get('commits')} for key,v in stars.items()}
payload=json.dumps({'labels':plain_data(labels),'rows':plain_data(rows),'hotRows':plain_data(hot_rows),'stars':star_counts,'marks':language_marks,'statusLanes':lanes},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
# The rows are a file of their own: the page shows its first 30 rows without reading 1.9 MB, and a return visit reuses them.
data_url='/directory-data.json?v='+hashlib.sha256(payload.encode()).hexdigest()[:16]
put('directory-data.json',payload)
page('index.html','Rust Rewrite Index · Software rewrites and alternatives',summary,f'<link rel="preload" href="{data_url}" as="fetch" crossorigin>'+hero+directory+f'<script src="{js_url}" data-directory="{data_url}" defer></script>','Leaderboard')
def contribute_bar(p):
    k=p['id']
    lead=f'<p>{tag("searched")}</p>' if p['status']=='searched' else ''
    buttons=(f'<a class="cta" href="/contribute/#report" data-report data-project="{esc(k)}" data-pr="{esc(contrib.new_file_url(k))}">Add rewrite</a>'
             f'<a class="cta-quiet" href="{esc(contrib.issue_url("fix-entry",project=k,title="Fix entry: "+p["name"]))}">Report a problem</a>'
             f'<a class="pr-link" href="{esc(contrib.new_file_url(k))}">Pull request</a>')
    return f'<aside class="contribute" id="contribute" aria-label="Contribute to this entry">{lead}<div class="contribute-actions">{buttons}</div></aside>'
def tasklink(p,c,issue):
    return f'<article class="record"><div class="meta">{esc(c["name"])} · {esc(issue["label"])}</div><a class="tasktitle" href="{esc(issue["url"])}">{esc(issue["title"])}</a><div class="linkrow">{link(path(p),p["name"])}</div></article>'
for p in ps:
    k=p['id'];st=p['status']; cat=p['cat']
    crumb=f'<nav class="breadcrumb" aria-label="Breadcrumb">{link("/#directory","Directory")} / {link(filt(category=cat),cat)}</nav>'
    head=titleblock(labels[st],p['name'],p['summary'])
    head+=contribute_bar(p)
    section='<section><h2>Structure</h2>'
    if p['architecture']:section+=f'<p>{esc(p["architecture"])}</p>'
    elif p.get('overview'):section+=f'<p>{esc(p["overview"])}</p>'
    tree=p.get('layout',{})
    if tree:
        base=p['tree']+quote(p['version'],safe='')+'/'
        dirs=[(n+'/',f'{count:,} files') for n,count in tree['directories']]
        files=[(n,'source file') for n in tree['files']]
        sample=(dirs[:5]+files[:max(2,6-len(dirs))])[:7]
        if sample:
            section+='<h3>Source tree</h3><ul class="parts">'+''.join('<li><code>'+link(base+quote(n),n)+'</code> · '+esc(description)+'</li>' for n,description in sample)+'</ul>'
        langs=', '.join(f'{language} ({count:,})' for language,count in tree['languages'][:5])
    if p['parts']:
        section+='<h3>Packages</h3><ul class="parts">'+''.join(f'<li><code>{esc(n)}</code> · {esc(d)}</li>' for n,d in p['parts'][:6])+'</ul>'
    section+='</section>'
    n=len(p['cases'])
    attempts=f'<section id="attempts"><h2>Rust attempts ({n})</h2>' if n else '<section id="attempts">'
    audit=p.get('headline_review')
    evidence=''
    if not p['cases'] and not p.get('review'):
        terms=quote(p['name']+' language:Rust')
        evidence+=f'<p>{link("https://github.com/search?type=repositories&q="+terms,"Search Rust repositories")}</p>'
    if tree and tree['languages']:
        rust_count=dict(tree['languages']).get('Rust',0)
        if rust_count:
            scan=f"The packaged source tree includes {rust_count:,} files with the .rs suffix."
        else:
            scan="The packaged source scan found zero files with the .rs suffix."
    for rank,c in enumerate(p['cases'],1):
        repo=c['url']
        extra=''
        if c.get('history'):extra+=link(c['history'],'Migration notes')
        if c.get('release'):extra+=link(c['release'],'4.0 release')
        if repo.startswith('https://github.com/') and len(repo.rstrip('/').split('/'))==5:
            extra+=link(repo.rstrip('/')+'/issues','Issue tracker')
        report=reports.get((k,repo.lower()))
        if report and github_repo(repo):
            for title,url in report_links(github_repo(repo),report):
                extra+=link(url,title)
        lineage=c.get('lineage')
        history=''
        key=github_repo(repo) or effort_repos.get(repo)
        facts=repo_facts(key,c['note'],stars_shown=True)
        owner=verified_owners.get((k,url_key(repo)))
        badge=owner_badge(owner,'#owner-'+attempt_anchor(c))
        attribution=''
        if owner:
            attribution=f'<div class="provenance" id="owner-{attempt_anchor(c)}"><strong>Upstream stewardship · {esc(owner["maintainer"])}</strong><p>{esc(owner["note"])}</p><small>Checked {esc(owner["checked"])} · '+ ' · '.join(link(src['url'],src['title']) for src in owner['sources'])+'</small></div>'
        credit=''
        if c.get('contributor'):
            built=' · built with '+esc(c['built_with']) if c.get('built_with') else ''
            credit=f'<p class="credit">Added by {link("https://github.com/"+c["contributor"],"@"+c["contributor"])}{built}</p>'
        elif c.get('corrected_by'):
            credit=f'<p class="credit">Corrected by {link("https://github.com/"+c["corrected_by"],"@"+c["corrected_by"])}</p>'
        attempts+=f'<article class="record" id="{attempt_anchor(c)}"><span class="attempt-rank">#{rank}</span> {tag(c["status"])}<h3 class="repo-heading">{link(repo,c["name"])}{badge}</h3><p>{esc(c["note"])}</p>{facts}{credit}<div class="linkrow">{source_link(repo,key)}{extra}{link(contrib.edit_file_url(k,c),'Correct entry')}</div>{'<span class="meta">Archived</span>' if c['archived'] and not facts else ''}{history}{attribution}</article>'
    attempts+='</section>'
    discovery=p.get('discovery')
    if discovery:
        discussion=discovery['discussion']; mention=discovery['mention']
        evidence+=f'<p>Mentioned in {link(mention["url"],mention["title"])}.</p><p>{link(discussion["url"],discussion["title"])}</p><details class="note"><summary>Note</summary><p>{esc(discussion["note"])}</p></details><ul>'+''.join('<li>'+link(r['url'],r['title'])+' · '+esc(r['date'])+'</li>' for r in discovery['submissions'])+'</ul>'
    if evidence:attempts+='<section><h2>Discussion</h2>'+evidence+'</section>'
    tasks=[(c,it) for c in p['cases'] for it in c['issues']]
    taskshtml='<section><h2>Upstream work</h2>'+''.join(tasklink(p,c,it) for c,it in tasks)+'</section>' if tasks else ''
    aside='<div class="aside">'
    original_key=github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or original_repos.get(k)
    if original_key in stars:
        aside+='<h3>Original</h3><p class="repo-name">'+link(stars[original_key]['url'],stars[original_key]['fullName'])+'</p>'+repo_facts(original_key,full=True)
    aside+='<h3>Links</h3><ul>'
    if p['upstream']:aside+='<li>'+link(p['upstream'],'Upstream')+'</li>'
    if p.get('source'):aside+='<li>'+link(p['source'],'Debian source package')+'</li><li>'+link(p['tree'],'Source files')+'</li>'
    aside+='</ul>'
    aside+=f'<h3>Category</h3>{link(filt(category=cat),cat)}</div>'
    page(f'projects/{k}/index.html',p['name']+' · Rust Rewrite Index',p['summary'],crumb+head+'<div class="detail"><div>'+attempts+section+'</div>'+aside+'</div>')
category_rows=[]
for cat in cats:
    members=[p for p in ps if p['cat']==cat]
    completed=sum(p['status'] in ('ported','implementation') for p in members)
    pending=sum(p['status']=='searched' or any(c['status']=='underway' for c in p['cases']) for p in members)
    category_rows.append((completed,len(members),pending,cat))
rank=''.join(f'<tr><td>{link(filt(category=cat),cat)}</td><td>{completed}</td><td>{link(filt(category=cat,lane="next"),str(pending))}</td><td>{total}</td></tr>' for completed,total,pending,cat in sorted(category_rows,key=lambda r:(-r[0],r[3])))
score=titleblock('','By category','')
score+='<table class="rank"><thead><tr><th>Category</th><th>Ports &amp; reimplementations</th><th>Next projects</th><th>Total</th></tr></thead><tbody>'+rank+'</tbody></table>'
score+='<div class="sectionhead"><h2>Upstream ports</h2></div><ul class="alllinks">'+''.join('<li>'+project_link(p)+'</li>' for p in wins if p['status']=='ported')+'</ul>'
page('scoreboard/index.html','Progress by category · Rust Rewrite Index','Project counts and rewrite targets by systems category.',score,'By category')
from crate_pages import render as render_statistics, tip, TIP_JS
stat_routes=render_statistics(ps,effort_repos,page,path,put)
allpage=titleblock('Complete directory','All projects',f'{len(ps)} projects · {len(cats)} categories')
for cat in cats:
    items=[p for p in ps if p['cat']==cat]
    allpage+=f'<section><div class="sectionhead"><h2>{esc(cat)}</h2><span class="meta">{len(items)} project{"s"*(len(items)!=1)}</span></div><ul class="alllinks">'+''.join('<li>'+project_link(p)+'</li>' for p in items)+'</ul></section>'
page('all/index.html','All projects · Rust Rewrite Index','Complete categorized directory of indexed systems projects.',allpage)
def contribute_page():
    prompt=(ROOT/'AGENT-PROMPT.md').read_text()
    put('join.txt',prompt)  # agents can fetch the prompt directly: riir.sharifhsn.dev/join.txt
    unclaimed=sorted((p for p in ps if p['status']=='searched'),key=lambda p:-stars.get(github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or original_repos.get(p['id']),{}).get('stars',-1))[:12]
    def target(p):
        key=github_repo(p['upstream']) or (p.get('github_repo') or '').lower() or original_repos.get(p['id'])
        return f'<li>{project_link(p,path(p)+"#contribute")}{starlink(key)}</li>'
    example=contrib.template(unclaimed[0]['id'],name='my-rewrite',url='https://github.com/octocat/my-rewrite')
    fields=[('project','The id in the project page URL: riir.sharifhsn.dev/projects/<b>ID</b>/. It must already be in the index.'),
            ('name','Repository or crate name.'),
            ('url','The public GitHub repository holding the Rust code.'),
            ('status','<code>underway</code> partial rewrite · <code>implementation</code> drop-in for a named interface · <code>alternative</code> own interface, same job · <code>component</code> Rust inside the original · <code>ported</code> upstream moved to Rust · <code>native</code> built in Rust.'),
            ('note','One sentence, at most 400 characters: what it covers and what is missing.'),
            ('contributor','GitHub username, shown as the credit. Empty for an anonymous report.'),
            ('submitted','Today, as YYYY-MM-DD.'),
            ('built_with','Optional. “Claude Code”, “Codex”, “by hand”: shown next to the credit.')]
    if credits:
        verbs=dict(rewrite='added',correction='corrected',removal='removed',project='added the project')
        def credit_line(c):
            who=link("https://github.com/"+c["handle"],"@"+c["handle"]) if c["handle"] else 'A site report'
            proj=link(path(byid[c["project"]]),byid[c["project"]]["name"])
            if c['kind']=='project':return f'{who} added {proj}'
            if c['kind']=='correction' and not c['status']:return f'{who} corrected {proj}'
            return f'{who} {verbs[c["kind"]]} {link(c["url"],c["name"])} for {proj}'+(' '+tag(c['status']) if c['kind']=='rewrite' else '')
        wall='<ol class="credits">'+''.join(f'<li>{credit_line(c)}<span class="meta">{esc(c["submitted"])}'+(' · '+esc(c['built_with']) if c['built_with'] else '')+'</span></li>' for c in reversed(credits))+'</ol>'
    else:
        wall='<p>None yet.</p>'
    body=titleblock('','Contribute','')
    fix_tip='Press Correct entry under the rewrite. GitHub opens its file with the current values; change the status or note, or add "remove": true and a "reason".'
    missing_tip='Add one file describing the original project. Rewrites of it can go in the same pull request.'
    red=sum(p['status']=='searched' for p in ps)
    body+=f'''<div class="report-start" id="report"><a class="cta" href="#report" data-report>Report a Rust effort</a><a class="pr-link" href="{esc(contrib.new_file_url("PROJECT-ID"))}">Pull request</a></div><div class="paths">
<section><h2>{tip('Fix an entry',fix_tip,'tip-fix')}</h2><p>{link(contrib.issue_url("fix-entry"),"Report a problem")}</p></section>
<section><h2>{tip('Missing project',missing_tip,'tip-missing')}</h2><p>{link(contrib.new_project_url(),"Add a project")}</p></section></div>
<section class="prose"><h2>No rewrite yet</h2><ul class="targets">{"".join(target(p) for p in unclaimed)}</ul><p>{link(filt(lane="red"),f"All {red}")}</p></section>
<section class="prose" id="agent"><h2>Agent prompt</h2><p>Replace <code>PROJECT_NAME</code>, <code>PROJECT_ID</code>, <code>OWNER</code>, <code>REPO</code> and <code>AGENT_NAME</code>.</p><div class="prompt-box"><button type="button" class="copy" data-copy="agent-prompt">Copy prompt</button><details class="prompt-more"><summary>Show</summary><pre id="agent-prompt">{esc(prompt)}</pre></details></div></section>
<section class="prose" id="format"><details class="section-more"><summary><h2>Submission file</h2></summary><p>Add one file, <code>contributions/&lt;project&gt;--&lt;owner&gt;--&lt;repo&gt;.json</code>, all lowercase:</p><pre>{esc(example)}</pre><table class="fields"><tbody>{"".join(f"<tr><th scope=row><code>{k}</code></th><td>{v}</td></tr>" for k,v in fields)}</tbody></table>
<h3>Checks</h3><ul><li>The file parses, uses only these fields, and names a project in the index or added in the same pull request.</li><li>The GitHub repository exists, is public, isn’t archived, and isn’t already listed for that project.</li><li>It is Rust: mainly Rust, a <code>Cargo.toml</code> at the root, or at least 30% Rust. A <code>component</code> or <code>ported</code> entry needs Rust inside the original repository.</li><li>The site still builds and passes its link and record checks.</li></ul><p>A pull request that only changes files in <code>contributions/</code> and passes these checks is merged and live within a few minutes. If a check fails, the pull request gets a comment saying what to fix. {link("https://github.com/"+contrib.REPO+"/blob/"+contrib.BRANCH+"/CONTRIBUTING.md","Contributing guide")}</p></details></section>
<section class="prose" id="contributors"><h2>Contributors</h2>{wall}</section>'''
    script='''<script>for(const b of document.querySelectorAll('button.copy'))b.addEventListener('click',async()=>{const t=document.getElementById(b.dataset.copy).textContent;try{await navigator.clipboard.writeText(t);b.textContent='Copied'}catch(e){const r=document.createRange();r.selectNodeContents(document.getElementById(b.dataset.copy));getSelection().removeAllRanges();getSelection().addRange(r);b.textContent='Selected · press Ctrl+C'}setTimeout(()=>b.textContent='Copy prompt',2500)})</script>'''
    page('contribute/index.html','Contribute · Rust Rewrite Index','Add your Rust rewrite to the index with one prefilled file, or report a missing effort or a wrong entry.',body+script+TIP_JS,'Contribute')
contribute_page()
page('404.html','Page not found · Rust Rewrite Index','Return to the directory.',titleblock('404','Not found','')+link('/','Leaderboard'))
for file in ('mark.png','processor.png','og.png'):
    shutil.copyfile(ROOT/'public'/file,OUT/file)
shutil.copytree(ROOT/'public/vendor',OUT/'vendor',dirs_exist_ok=True)
shutil.copytree(ROOT/'public/languages',OUT/'languages',dirs_exist_ok=True)
shutil.copytree(ROOT/'public/og',OUT/'og',dirs_exist_ok=True)
(OUT/'icons').mkdir(exist_ok=True)
for stale in (OUT/'icons').glob('*.png'):
    if stale.stem not in marks:stale.unlink()
for k in marks:
    shutil.copyfile(ROOT/'public/icons'/(k+'.png'),OUT/'icons'/(k+'.png'))
put('catalog.json',json.dumps(ps,ensure_ascii=False,separators=(',',':'))+'\n')
put('_headers','''/assets/*
  Cache-Control: public, max-age=31536000, immutable
/directory-data.json
  Cache-Control: public, max-age=86400
/icons/*
  Cache-Control: public, max-age=86400
/languages/*
  Cache-Control: public, max-age=86400
/vendor/*
  Cache-Control: public, max-age=86400
/og/*
  Cache-Control: public, max-age=86400
''')
put('robots.txt',f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n')
put('sitemap.xml','<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+xml(BASE+r)+'</loc></url>' for r in ['/','/all/','/scoreboard/','/contribute/']+stat_routes+[path(p) for p in ps])+'</urlset>')
print(f'{len(ps)} pages, {len(cats)} categories, {len(wins)} ports and implementations, {len(work)} open tasks')
# A project removed from the data leaves no stale page behind.
for stale in (OUT/'projects').iterdir():
    if stale.is_dir() and stale.name not in byid:shutil.rmtree(stale)
