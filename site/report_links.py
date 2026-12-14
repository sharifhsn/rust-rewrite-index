"""GitHub links for public records from bot/intake.py."""
from urllib.parse import quote
from contributions import REPO

def report_links(repository, report):
    base = 'https://github.com/' + repository.lower()
    rev = report.get('revision')
    if isinstance(rev, str) and len(rev)==40 and all(ch in '0123456789abcdef' for ch in rev):
        yield 'Source revision', base+'/tree/'+rev
        document = report.get('document')
        if isinstance(document,str) and document and '..' not in document.split('/'):
            yield 'Project documentation', base+'/blob/'+rev+'/'+quote(document,safe='/')
    pull = str(report.get('pull') or '').lower()
    if pull.startswith(base+'/pull/') and pull.removeprefix(base+'/pull/').isdigit():
        yield 'Merged change', pull
    number = report.get('issue')
    if type(number) is int and number>0:
        yield 'Report', 'https://github.com/'+REPO+'/issues/'+str(number)
