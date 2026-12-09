"""Show open pull requests that already cover a project, so parallel contributors don't duplicate work.

Usage:
  python3 site/claims.py PROJECT_ID [PROJECT_ID ...]
  python3 site/claims.py --pr N contributions/FILE.json [...]   # CI: list other open PRs for the same projects

A pull request that adds contributions/<project>--<owner>--<repo>.json claims that
project for that repository, draft or not. Needs the `gh` CLI. Never fails a build:
overlapping work is allowed, it just has to be visible.
"""
import json, subprocess, sys
from pathlib import Path
from contributions import REPO


def open_prs():
    out = subprocess.run(['gh', 'pr', 'list', '--repo', REPO, '--state', 'open', '--limit', '300',
                          '--json', 'number,title,url,isDraft,author,files'],
                         capture_output=True, text=True)
    if out.returncode:
        print('Could not list pull requests:', out.stderr.strip())
        return []
    return json.loads(out.stdout)


def projects_in(paths):
    return {Path(p).name.split('--')[0] for p in paths
            if p.startswith('contributions/') and p.endswith('.json') and '--' in Path(p).name}


def main(args):
    skip = None
    if args[:1] == ['--pr']:
        skip, args = int(args[1]), args[2:]
        wanted = projects_in(args)
    else:
        wanted = {a.lower() for a in args}
    if not wanted:
        print(__doc__)
        return 0
    found = 0
    for pr in open_prs():
        if pr['number'] == skip:
            continue
        overlap = wanted & projects_in(f['path'] for f in pr['files'])
        for project in sorted(overlap):
            found += 1
            state = 'draft' if pr['isDraft'] else 'open'
            print(f'{project}: #{pr["number"]} ({state}, @{pr["author"]["login"]}) {pr["title"]} {pr["url"]}')
    if not found:
        print('No other open pull requests for', ', '.join(sorted(wanted)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
