"""Community submissions: one JSON file per Rust effort under contributions/.

Each file adds one Rust effort to an existing catalog project and credits the
contributor on the project page and on /contribute/. CONTRIBUTING.md documents
the schema; check_contribution.py checks a file against GitHub before merge.
"""
import json, re
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode
from research_records import STATUS_ORDER, public_link

ROOT = Path(__file__).resolve().parent
# The public repository keeps contributions/ beside site/; the working copy keeps it here.
DIR = ROOT/'contributions' if (ROOT/'contributions').is_dir() else ROOT.parent/'contributions'
# Public GitHub repository that receives pull requests and issues.
REPO = 'sharifhsn/rust-rewrite-index'
BRANCH = 'main'
FIELDS = {'project', 'name', 'url', 'status', 'note', 'contributor', 'submitted'}
OPTIONAL = {'built_with'}
HANDLE = re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$')

def problems(record, known_ids):
    """Schema problems for one submission; empty when the record is well-formed."""
    out = []
    if not isinstance(record, dict): return ['The file must hold one JSON object.']
    missing = FIELDS - set(record)
    extra = set(record) - FIELDS - OPTIONAL
    if missing: out.append('Missing fields: ' + ', '.join(sorted(missing)))
    if extra: out.append('Unknown fields: ' + ', '.join(sorted(extra)))
    if missing: return out
    if record['project'] not in known_ids:
        out.append(f'Unknown project id {record["project"]!r}. Use the id from the project page URL, '
                   'or open a "Suggest a project" issue.')
    if record['status'] not in STATUS_ORDER:
        out.append('status must be one of ' + ', '.join(STATUS_ORDER))
    if not public_link(record['url']) or not record['url'].startswith('https://'):
        out.append('url must be an https link to the Rust repository')
    for field in ('name', 'note'):
        if not isinstance(record[field], str) or not record[field].strip():
            out.append(f'{field} must be non-empty text')
    if isinstance(record['note'], str) and len(record['note']) > 400:
        out.append('note must be at most 400 characters')
    if not HANDLE.match(str(record['contributor']).removeprefix('@')):
        out.append('contributor must be a GitHub username')
    try: date.fromisoformat(record['submitted'])
    except (TypeError, ValueError): out.append('submitted must be a YYYY-MM-DD date')
    if 'built_with' in record and (not isinstance(record['built_with'], str) or len(record['built_with']) > 60):
        out.append('built_with must be short text, such as "Claude Code" or "by hand"')
    return out

def load():
    """All submissions as (path, record), sorted by date then file name."""
    if not DIR.exists(): return []
    items = [(f, json.loads(f.read_text())) for f in sorted(DIR.glob('*.json'))]
    return sorted(items, key=lambda item: (str(item[1].get('submitted', '')), item[0].name))

def apply_contributions(projects):
    """Add each submission as a case on its project and return the credit list."""
    by_id = {p['id']: p for p in projects}
    credits = []
    for path, record in load():
        issues = problems(record, by_id)
        if issues: raise ValueError(f'{path.name}: ' + '; '.join(issues))
        p = by_id[record['project']]
        key = record['url'].rstrip('/').casefold()
        if any(c['url'].rstrip('/').casefold() == key for c in p['cases']):
            continue  # already documented by the research ledger
        handle = record['contributor'].removeprefix('@')
        case = dict(name=record['name'], url=record['url'], note=record['note'], status=record['status'],
                    checked=record['submitted'], issues=[], contributor=handle)
        if record.get('built_with'): case['built_with'] = record['built_with']
        p['cases'].append(case)
        p['cases'].sort(key=lambda c: STATUS_ORDER.index(c['status']))
        p['status'] = p['cases'][0]['status']
        credits.append(dict(handle=handle, project=p['id'], name=record['name'], url=record['url'],
                            status=record['status'], submitted=record['submitted'],
                            built_with=record.get('built_with', '')))
    return credits

def filename(project_id, repo_url='https://github.com/YOUR-NAME/YOUR-REPO'):
    parts = [x for x in repo_url.split('/')[3:5] if x]
    return '--'.join([project_id] + parts).lower() + '.json'

def template(project_id, name='YOUR-REPO', url='https://github.com/YOUR-NAME/YOUR-REPO', status='underway'):
    return json.dumps(dict(project=project_id, name=name, url=url, status=status,
                           note='One sentence: what your Rust version covers and what is still missing.',
                           contributor='YOUR-GITHUB-NAME', submitted=date.today().isoformat(),
                           built_with='Claude Code'), indent=2) + '\n'

def new_file_url(project_id):
    """GitHub web-editor link that opens a prefilled contribution file; GitHub forks and opens the PR."""
    query = urlencode({'filename': 'contributions/' + filename(project_id), 'value': template(project_id)}, quote_via=quote)
    return f'https://github.com/{REPO}/new/{BRANCH}?{query}'

def issue_url(form, **fields):
    """Prefilled GitHub issue-form link; field ids match .github/ISSUE_TEMPLATE/*.yml."""
    return f'https://github.com/{REPO}/issues/new?' + urlencode(dict(template=form + '.yml', **fields), quote_via=quote)
