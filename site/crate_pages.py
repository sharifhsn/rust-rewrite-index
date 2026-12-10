"""Statistics pages: share of indexed Rust efforts that depend on each crate.

Reads only the committed crate-deps.json (written by crate_stats.py).
"""
import json
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote
from crate_categories import CATEGORIES
from repo_stats import github_repo

ROOT = Path(__file__).resolve().parent
BASE = 'https://riir.sharifhsn.dev'
MONTH = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def esc(v):
    return escape(str(v), quote=True)


def day(iso):
    y, m, d = iso[:10].split('-')
    return f'{MONTH[int(m) - 1]} {int(d)}, {y}'


def slug(text):
    return ''.join(c if c.isalnum() else '-' for c in text.lower()).strip('-')


def pct(n, total):
    if not total or not n:
        return '0%'
    return '&lt;1%' if 100 * n / total < 0.5 else f'{100 * n / total:.0f}%'


def efforts(ps, effort_repos):
    """repo key -> {'name', 'url', 'projects': [project, ...]} for every effort on GitHub."""
    out = {}
    for p in ps:
        for c in p['cases']:
            key = github_repo(c['url']) or effort_repos.get(c['url'])
            if not key:
                continue
            entry = out.setdefault(key, dict(name=c['name'], url=c['url'], projects=[]))
            if p not in entry['projects']:
                entry['projects'].append(p)
    return out


TOML_TIP = 'Share of rewrites naming the crate in the root or a member Cargo.toml. A workspace counts once.'
LOCK_TIP = 'Share of rewrites with the crate anywhere in Cargo.lock.'
# Escape hides an open tooltip (WCAG 1.4.13); moving the pointer or focus away resets it.
TIP_JS = ('<script>addEventListener("keydown",e=>{if(e.key=="Escape")document.querySelectorAll(".tip:hover,.tip:focus")'
          '.forEach(t=>t.classList.add("tipoff"))});addEventListener("pointerover",e=>{if(!e.target.closest(".tipoff"))'
          'document.querySelectorAll(".tipoff").forEach(t=>t.classList.remove("tipoff"))});'
          'addEventListener("focusin",()=>document.querySelectorAll(".tipoff").forEach(t=>t.classList.remove("tipoff")))</script>')


def tip(label, text, id):
    return (f'<span class="tip" tabindex="0" aria-describedby="{id}">{label}'
            f'<span class="tipbox" role="tooltip" id="{id}">{esc(text)}</span></span>')


def render(ps, effort_repos, page, project_path, write_json):
    """Write statistics/index.html and one page per crate entry; return their routes."""
    cache_file = ROOT / 'crate-deps.json'
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    known = efforts(ps, effort_repos)
    toml = {k: r for k, r in cache.items() if k in known and r.get('sha') and not r.get('error')}
    lock = {k: r for k, r in toml.items() if r.get('lock') is not None}
    lock_sets = {k: set(r['lock']) for k, r in lock.items()}
    workspaces = sum(1 for r in toml.values() if r.get('workspace'))
    n_toml = Counter(c for r in toml.values() for c in set(r['deps']))
    n_lock = Counter(c for s in lock_sets.values() for c in s)
    reads = sorted(r['read'] for r in cache.values() if r.get('read'))
    when = (day(reads[0]) if day(reads[0]) == day(reads[-1]) else f'{day(reads[0])} – {day(reads[-1])}') if reads else 'never'

    def blob(rec, path):
        return f'https://github.com/{rec["repo"]}/blob/{rec["sha"]}/{quote(path)}'

    def who(key):
        e = known[key]
        projects = ', '.join(f'<a href="{esc(project_path(p))}">{esc(p["name"])}</a>' for p in e['projects'])
        return f'<a href="{esc(e["url"])}">{esc(e["name"])}</a>', projects

    def listing(rows, file_of):
        if not rows:
            return '<p class="meta">None.</p>'
        body = ''
        for key in sorted(rows, key=lambda k: known[k]['name'].casefold()):
            rec = cache[key]
            effort, projects = who(key)
            path = file_of(key)
            only = known[key]['projects']
            row = f'<a class="rowlink" href="{esc(project_path(only[0]))}" aria-label="{esc(only[0]["name"])} page"></a>' if len(only) == 1 else ''
            body += ('<tr class="rowlinked">' if row else '<tr>') + f'<td>{effort}{row}</td><td>{projects}</td><td><a href="{esc(blob(rec, path))}" title="{rec["sha"][:7]}"><code>{esc(path)}</code></a></td></tr>'
        return '<table class="deplist"><thead><tr><th>Rust effort</th><th>Project</th><th>Manifest</th></tr></thead><tbody>' + body + '</tbody></table>'

    nav = '<nav class="linkrow statnav" aria-label="Categories">' + ''.join(
        f'<a href="#{slug(cat)}">{esc(cat)}</a>' for cat, _ in CATEGORIES) + '</nav>'
    sections = ''
    routes = ['/statistics/']
    for cat, entries in CATEGORIES:
        rows = []
        for label, crates in entries:
            direct = [k for k, r in toml.items() if any(c in r['deps'] for c in crates)]
            anywhere = [k for k in lock_sets if any(c in lock_sets[k] for c in crates)]
            rows.append((len(direct), len(anywhere), label, crates, direct, anywhere))
            route = f'/statistics/{slug(crates[0])}/'
            routes.append(route)
            names = ' or '.join(f'<code>{esc(c)}</code>' for c in crates)
            head = (f'<nav class="breadcrumb" aria-label="Breadcrumb"><a href="/statistics/">Statistics</a> / '
                    f'<a href="/statistics/#{slug(cat)}">{esc(cat)}</a></nav>'
                    f'<div class="pagehead"><h1>{esc(label)}</h1><p>{names} · read {when}</p></div>')
            body = (f'<section class="prose" id="toml"><h2>{tip('Cargo.toml', TOML_TIP, 'tip-toml')} · {len(direct)} of {len(toml)} · {pct(len(direct), len(toml))}</h2>'
                    + listing(direct, lambda k: next(cache[k]['deps'][c] for c in crates if c in cache[k]['deps'])) + '</section>'
                    f'<section class="prose" id="lock"><h2>{tip('Cargo.lock', LOCK_TIP, 'tip-lock')} · {len(anywhere)} of {len(lock)} · {pct(len(anywhere), len(lock))}</h2>'
                    + listing(anywhere, lambda k: 'Cargo.lock') + '</section>')
            page(f'statistics/{slug(crates[0])}/index.html', f'{label} · Statistics · Rust Rewrite Index',
                 f'Rust rewrites that depend on {label}.', head + body + TIP_JS, 'Statistics')
        rows = sorted((r for r in rows if r[0] or r[1]), key=lambda r: (-r[0], -r[1], r[2]))
        top = max([r[0] / len(toml) for r in rows if toml] + [r[1] / len(lock) for r in rows if lock] + [1e-9])
        trs = ''
        for d, a, label, crates, _, _ in rows:
            route = f'/statistics/{slug(crates[0])}/'
            dp, ap = (100 * d / len(toml) / top if toml else 0), (100 * a / len(lock) / top if lock else 0)
            trs += (f'<tr><th scope="row"><a href="{route}">{esc(label)}</a></th>'
                    f'<td><a class="statval" href="{route}#toml">{pct(d, len(toml))}<small>{d}</small></a><span class="statbar" style="width:{dp:.1f}%"></span></td>'
                    f'<td><a class="statval" href="{route}#lock">{pct(a, len(lock))}<small>{a}</small></a><span class="statbar statbar-lock" style="width:{ap:.1f}%"></span></td></tr>')
        sections += (f'<section id="{slug(cat)}"><div class="sectionhead"><h2>{esc(cat)}</h2></div>'
                     f'<table class="stats"><thead><tr><th scope="col">Crate</th><th scope="col">{tip('Cargo.toml', TOML_TIP, f'tip-toml-{slug(cat)}')}</th><th scope="col">{tip('Cargo.lock', LOCK_TIP, f'tip-lock-{slug(cat)}')}</th></tr></thead><tbody>{trs}</tbody></table></section>')
    head = ('<div class="pagehead"><h1>Statistics</h1>'
            f'<div class="tally"><span><strong>{len(toml)}</strong> with Cargo.toml</span>'
            f'<span><strong>{len(lock)}</strong> with Cargo.lock</span><span><strong>{workspaces}</strong> workspaces</span><span>Read {when}</span></div></div>')
    # Read by the Rust GUI site: keep rewrites.toml, read.first/last, pages[*].{crates,url,toml}, crates[name][0].
    write_json('statistics/crates.json', json.dumps(dict(
        read=dict(first=reads[0][:10] if reads else None, last=reads[-1][:10] if reads else None),
        rewrites=dict(toml=len(toml), lock=len(lock), workspaces=workspaces),
        pages={crates[0]: dict(label=label, crates=crates, url=f'{BASE}/statistics/{slug(crates[0])}/',
                                toml=sum(1 for r in toml.values() if any(c in r['deps'] for c in crates)),
                                lock=sum(1 for v in lock_sets.values() if any(c in v for c in crates)))
               for _, entries in CATEGORIES for label, crates in entries},
        crates={c: [n_toml.get(c, 0), n_lock.get(c, 0)] for c in sorted(set(n_toml) | set(n_lock))},
    ), separators=(',', ':')))
    page('statistics/index.html', 'Statistics · Rust Rewrite Index',
         'Crates used by indexed Rust rewrites, as a share of rewrites, from their Cargo.toml and Cargo.lock.',
         head + nav + sections + TIP_JS, 'Statistics')
    return routes
