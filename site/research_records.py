"""Apply the dated review ledger to the frozen pre-audit catalog."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from datetime import date

ROOT = Path(__file__).resolve().parent
STATUS_ORDER = ['ported', 'implementation', 'underway', 'component', 'alternative', 'native']
def public_link(url):
    parsed = urlsplit(url)
    return parsed.scheme in {'https','http'} and bool(parsed.hostname)

def apply_reviews(projects):
    queue = set(json.loads((ROOT/'research/queue.json').read_text()))
    target = ROOT/'research/reviews.json'
    reviews = json.loads(target.read_text()) if target.exists() else {}
    by_id = {p['id']: p for p in projects}
    if not set(reviews) <= queue <= set(by_id):
        raise ValueError('Review ledger does not match the original queue')
    for key, review in reviews.items():
        date.fromisoformat(review['checked'])
        sources = review['sources']
        if not review['note'].strip() or not sources or any(not s['title'] or not public_link(s['url']) for s in sources):
            raise ValueError(f'Incomplete review evidence for {key}')
        cases = list(review['cases'])
        for case in cases:
            if case['status'] not in STATUS_ORDER or not case['name'] or not case['note'] or not public_link(case['url']):
                raise ValueError(f'Incomplete Rust relationship for {key}')
            case.setdefault('checked',review['checked'])
            case.setdefault('issues',[])
        cases.sort(key=lambda c: STATUS_ORDER.index(c['status']))
        by_id[key].update(cases=cases, status=cases[0]['status'] if cases else 'searched',
                          review={field:review[field] for field in ('checked','note','sources')})
    return len(queue),len(reviews)
