"""Community data: one JSON file per contribution under contributions/.

Two kinds of file:

  contributions/<project>--<owner>--<repo>.json   one Rust rewrite of one project.
      If the index already lists that repository for the project, the file corrects
      its name, status or note, or removes it ("remove": true with a "reason").
      Otherwise it adds the rewrite.
  contributions/<project>.json                    one original project.
      If the id is new, the file adds the project. If the id exists, the file
      corrects its name, category, summary or upstream link.

The build applies project files first, then rewrite files. check_contribution.py
checks files against GitHub before the merger accepts them. CONTRIBUTING.md is the
public guide to the same schema.
"""
import json, re
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode
from research_records import STATUS_ORDER, public_link

ROOT = Path(__file__).resolve().parent
# The public repository keeps contributions/ beside site/.
DIR = ROOT/'contributions' if (ROOT/'contributions').is_dir() else ROOT.parent/'contributions'
REPO = 'sharifhsn/rust-rewrite-index'
BRANCH = 'main'
CATEGORIES = ['Compilers & runtimes', 'Containers & virtualization', 'Databases & indexing', 'Filesystems & storage',
              'Graphics & devices', 'Kernels & boot', 'Libraries & formats', 'Monitoring & resilience',
              'Networks & protocols', 'Packages & source control', 'Security & identity', 'Servers & proxies',
              'Shells & utilities', 'System services']
HANDLE = re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$')
PROJECT_ID = re.compile(r'^[a-z0-9][a-z0-9.+-]{0,63}$')
REWRITE_FILE = re.compile(r'^([a-z0-9][a-z0-9.+-]*)--([a-z0-9._-]+)--([a-z0-9._-]+)\.json$')
PROJECT_FILE = re.compile(r'^([a-z0-9][a-z0-9.+-]*)\.json$')
GITHUB_REPO = re.compile(r'^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$')
from repo_stats import repo_key

REWRITE_FIELDS = {'project', 'name', 'url', 'status', 'note', 'contributor', 'submitted'}
REWRITE_OPTIONAL = {'built_with', 'remove', 'reason'}
PROJECT_FIELDS = {'project', 'contributor', 'submitted'}
PROJECT_OPTIONAL = {'name', 'category', 'summary', 'repo', 'upstream', 'reason'}
NEW_PROJECT_NEEDS = {'name', 'category', 'summary', 'repo'}


def kind(path):
    """'rewrite', 'project' or None for a file name under contributions/."""
    name = Path(path).name
    if REWRITE_FILE.match(name): return 'rewrite'
    if PROJECT_FILE.match(name): return 'project'
    return None


def _common(record, required, optional):
    out = []
    if not isinstance(record, dict): return ['The file must hold one JSON object.'], True
    missing = required - set(record)
    extra = set(record) - required - optional
    if missing: out.append('Missing fields: ' + ', '.join(sorted(missing)))
    if extra: out.append('Unknown fields: ' + ', '.join(sorted(extra)))
    if missing: return out, True
    # An empty contributor is an anonymous report from the site's report form.
    if record['contributor'] != '' and not HANDLE.match(str(record['contributor']).removeprefix('@')):
        out.append('contributor must be a GitHub username, or empty')
    try: date.fromisoformat(record['submitted'])
    except (TypeError, ValueError): out.append('submitted must be a YYYY-MM-DD date')
    if 'reason' in record and (not isinstance(record['reason'], str) or not record['reason'].strip() or len(record['reason']) > 400):
        out.append('reason must be text of at most 400 characters')
    return out, False


def _text(record, field, limit):
    v = record.get(field)
    if not isinstance(v, str) or not v.strip(): return [f'{field} must be non-empty text']
    if len(v) > limit: return [f'{field} must be at most {limit} characters']
    return []


def rewrite_problems(record, known_ids):
    """Schema problems for one rewrite file; empty when well-formed."""
    out, stop = _common(record, REWRITE_FIELDS, REWRITE_OPTIONAL)
    if stop: return out
    if record['project'] not in known_ids:
        out.append(f'Unknown project id {record["project"]!r}. Use the id from the project page URL, '
                   f'or add contributions/{record["project"]}.json to add the project in the same pull request.')
    if record['status'] not in STATUS_ORDER:
        out.append('status must be one of ' + ', '.join(STATUS_ORDER))
    if not public_link(record['url']) or not record['url'].startswith('https://'):
        out.append('url must be an https link to the Rust repository')
    out += _text(record, 'name', 100) + _text(record, 'note', 400)
    if 'built_with' in record and (not isinstance(record['built_with'], str) or len(record['built_with']) > 60):
        out.append('built_with must be short text, such as "Claude Code" or "by hand"')
    if 'remove' in record:
        if record['remove'] is not True: out.append('remove must be true, or left out')
        elif 'reason' not in record: out.append('A removal needs a reason: what is wrong with the listed rewrite')
    return out


def project_problems(record, known_ids):
    """Schema problems for one project file; empty when well-formed."""
    out, stop = _common(record, PROJECT_FIELDS, PROJECT_OPTIONAL)
    if stop: return out
    pid = record['project']
    if not isinstance(pid, str) or not PROJECT_ID.match(pid):
        return out + ['project must be a lowercase id: letters, digits, ".", "+" or "-"']
    new = pid not in known_ids
    if new and NEW_PROJECT_NEEDS - set(record):
        out.append(f'{pid!r} is not in the index yet. A new project needs: ' + ', '.join(sorted(NEW_PROJECT_NEEDS)))
    if not new and not (set(record) & {'name', 'category', 'summary', 'repo', 'upstream'}):
        out.append('Change at least one of name, category, summary, repo or upstream')
    if 'name' in record: out += _text(record, 'name', 80)
    if 'summary' in record: out += _text(record, 'summary', 300)
    if 'category' in record and record['category'] not in CATEGORIES:
        out.append('category must be one of: ' + '; '.join(CATEGORIES))
    if 'repo' in record and not repo_key(record['repo']):
        out.append('repo must be the original project\'s public Git repository, such as https://github.com/OWNER/REPO or https://gitlab.com/GROUP/REPO')
    if 'upstream' in record and (not public_link(str(record['upstream'])) or not str(record['upstream']).startswith('https://')):
        out.append('upstream must be an https link to the project\'s home page')
    return out


def problems(record, known_ids):
    """Kept for callers that only know rewrite files."""
    return rewrite_problems(record, known_ids)


def load():
    """All contribution files as (path, record), sorted by date then file name."""
    if not DIR.exists(): return []
    items = [(f, json.loads(f.read_text())) for f in sorted(DIR.glob('*.json'))]
    return sorted(items, key=lambda item: (str(item[1].get('submitted', '')), item[0].name))


def _norm(url): return url.rstrip('/').casefold()


def new_project(record):
    gh = GITHUB_REPO.match(record['repo'])
    return dict(id=record['project'], name=record['name'], cat=record['category'], summary=record['summary'],
                architecture='', upstream=record.get('upstream') or record['repo'], repo=record['repo'],
                github_repo='/'.join(gh.groups()) if gh else '', parts=[], cases=[], status='unassessed',
                contributor=record['contributor'].removeprefix('@'), contributed=True)


def apply_project(projects, by_id, record):
    pid = record['project']
    handle = record['contributor'].removeprefix('@')
    if pid not in by_id:
        p = new_project(record)
        projects.append(p); by_id[pid] = p
        return dict(kind='project', handle=handle, project=pid, name=p['name'], url=record['repo'],
                    status='', submitted=record['submitted'], built_with='')
    p = by_id[pid]
    if 'name' in record: p['name'] = record['name']
    if 'category' in record: p['cat'] = record['category']
    if 'summary' in record: p['summary'] = record['summary']
    if 'upstream' in record: p['upstream'] = record['upstream']
    if 'repo' in record:
        gh = GITHUB_REPO.match(record['repo'])
        p['repo'], p['github_repo'] = record['repo'], '/'.join(gh.groups()) if gh else ''
    return dict(kind='correction', handle=handle, project=pid, name=p['name'], url=record.get('repo') or p['upstream'],
                status='', submitted=record['submitted'], built_with='')


def apply_rewrite(by_id, record):
    p = by_id[record['project']]
    handle = record['contributor'].removeprefix('@')
    key = _norm(record['url'])
    existing = next((c for c in p['cases'] if _norm(c['url']) == key), None)
    credit = dict(handle=handle, project=p['id'], name=record['name'], url=record['url'], status=record['status'],
                  submitted=record['submitted'], built_with=record.get('built_with', ''))
    if record.get('remove'):
        if existing: p['cases'].remove(existing)
        credit['kind'] = 'removal'
    elif existing:
        existing.update(name=record['name'], status=record['status'], note=record['note'],
                        checked=record['submitted'], corrected_by=handle)
        credit['kind'] = 'correction'
    else:
        case = dict(name=record['name'], url=record['url'], note=record['note'], status=record['status'],
                    checked=record['submitted'], issues=[], contributor=handle)
        if record.get('built_with'): case['built_with'] = record['built_with']
        p['cases'].append(case)
        credit['kind'] = 'rewrite'
    p['cases'].sort(key=lambda c: STATUS_ORDER.index(c['status']))
    if p['cases']: p['status'] = p['cases'][0]['status']
    elif p['status'] in STATUS_ORDER: p['status'] = 'searched' if p.get('review') else 'unassessed'
    return credit


def apply_contributions(projects):
    """Apply every contribution file to the catalog and return the credit list."""
    by_id = {p['id']: p for p in projects}
    items = load()
    credits = []
    for path, record in items:
        if kind(path) != 'project': continue
        issues = project_problems(record, by_id)
        if issues: raise ValueError(f'{path.name}: ' + '; '.join(issues))
        if path.name != record['project'] + '.json': raise ValueError(f'{path.name}: name the file {record["project"]}.json')
        credits.append(apply_project(projects, by_id, record))
    for path, record in items:
        k = kind(path)
        if k == 'project': continue
        if k is None: raise ValueError(f'{path.name}: not a contribution file name')
        issues = rewrite_problems(record, by_id)
        if issues: raise ValueError(f'{path.name}: ' + '; '.join(issues))
        credits.append(apply_rewrite(by_id, record))
    return credits


def filename(project_id, repo_url='https://github.com/YOUR-NAME/YOUR-REPO'):
    """PROJECT--OWNER--REPO.json from the first two path parts. A repository at a single path,
    such as https://git.suckless.org/dwm, takes its host's name as the owner."""
    host, *path = [x for x in repo_url.split('?')[0].split('#')[0].split('/')[2:] if x]
    if len(path) == 1: path = [host.split('.')[-2] if '.' in host else host, path[0]]
    clean = lambda s: re.sub(r'[^a-z0-9._-]', '', s.lower().removesuffix('.git'))
    return '--'.join([project_id] + [clean(x) for x in path[:2]]) + '.json'


def template(project_id, name='YOUR-REPO', url='https://github.com/YOUR-NAME/YOUR-REPO', status='underway'):
    return json.dumps(dict(project=project_id, name=name, url=url, status=status,
                           note='One sentence: what your Rust version covers and what is still missing.',
                           contributor='YOUR-GITHUB-NAME', submitted=date.today().isoformat(),
                           built_with='Claude Code'), indent=2) + '\n'


def project_template(project_id='PROJECT-ID'):
    return json.dumps(dict(project=project_id, name='Project name', category=CATEGORIES[0],
                           summary='One sentence: what the original project is.',
                           repo='https://github.com/OWNER/REPO', contributor='YOUR-GITHUB-NAME',
                           submitted=date.today().isoformat()), indent=2) + '\n'


def new_file_url(project_id):
    """GitHub web-editor link that opens a prefilled contribution file; GitHub forks and opens the PR."""
    query = urlencode({'filename': 'contributions/' + filename(project_id), 'value': template(project_id)}, quote_via=quote)
    return f'https://github.com/{REPO}/new/{BRANCH}?{query}'


def edit_file_url(project_id, case):
    """Prefilled file that corrects or removes one listed rewrite."""
    body = json.dumps(dict(project=project_id, name=case['name'], url=case['url'], status=case['status'],
                           note=case['note'], contributor='YOUR-GITHUB-NAME', submitted=date.today().isoformat()),
                      indent=2) + '\n'
    name = filename(project_id, case['url'])
    if (DIR/name).exists():
        return f'https://github.com/{REPO}/edit/{BRANCH}/contributions/{name}'
    query = urlencode({'filename': 'contributions/' + name, 'value': body}, quote_via=quote)
    return f'https://github.com/{REPO}/new/{BRANCH}?{query}'


def new_project_url():
    query = urlencode({'filename': 'contributions/PROJECT-ID.json', 'value': project_template()}, quote_via=quote)
    return f'https://github.com/{REPO}/new/{BRANCH}?{query}'


def issue_url(form, **fields):
    """Prefilled GitHub issue-form link; field ids match .github/ISSUE_TEMPLATE/*.yml."""
    return f'https://github.com/{REPO}/issues/new?' + urlencode(dict(template=form + '.yml', **fields), quote_via=quote)
