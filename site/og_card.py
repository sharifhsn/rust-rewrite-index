"""Render the 1200x630 social card (public/og.png) from the built catalog.

Run after build.py, before a release whose headline numbers changed:
    python3 og_card.py && python3 build.py
Needs Google Chrome; set CHROME to override the binary path.
"""
import json, os, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHROME = os.environ.get('CHROME', 'google-chrome')

def numbers():
    ps = json.loads((ROOT/'dist/catalog.json').read_text())
    return (len(ps), sum(p['status'] in ('ported', 'implementation') for p in ps),
            sum(p['status'] == 'searched' for p in ps))

def html(total, wins, open_):
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0}}
body{{width:1200px;height:630px;background:#fff;color:#24282a;font-family:"Source Sans 3","Helvetica Neue",Arial,sans-serif;overflow:hidden}}
.bar{{height:84px;background:#24282a;border-bottom:6px solid #984320;display:flex;align-items:center;gap:18px;padding:0 64px;color:#fff;font-size:34px;font-weight:700}}
.bar img{{width:48px;height:48px;image-rendering:pixelated}}
main{{padding:46px 64px 0}}
h1{{font-size:76px;line-height:1.02;letter-spacing:-1.5px}}
h1 em{{font-style:normal;color:#984320}}
.stats{{display:flex;gap:48px;margin-top:40px}}
.stat strong{{display:block;font-size:64px;line-height:1;font-variant-numeric:tabular-nums}}
.stat span{{font-size:26px;color:#60676a}}
.stat.open strong{{color:#b63d3c}}
.foot{{position:absolute;left:64px;right:64px;bottom:40px;display:flex;justify-content:space-between;align-items:center}}
.url{{font-size:30px;color:#235881;font-weight:600}}
</style></head><body>
<div class="bar"><img src="file://{ROOT}/public/mark.png" alt="">Rust Rewrite Index</div>
<main><h1><em>{open_}</em> well-known projects have<br>no Rust rewrite yet.</h1>
<div class="stats"><div class="stat"><strong>{total:,}</strong><span>projects tracked</span></div>
<div class="stat"><strong>{wins}</strong><span>ports &amp; reimplementations</span></div></div></main>
<div class="foot"><span class="url">riir.sharifhsn.dev</span></div>
</body></html>'''

def main():
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp)/'card.html'
        page.write_text(html(*numbers()))
        out = ROOT/'public/og.png'
        subprocess.run([CHROME, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
                        '--password-store=basic', '--use-mock-keychain', '--no-first-run', '--disable-dev-shm-usage',
                        f'--user-data-dir={tmp}/profile', '--window-size=1200,630', '--allow-file-access-from-files',
                        f'--screenshot={out}', page.as_uri()], check=True, capture_output=True, timeout=120)
    print('Wrote', out, 'with', numbers())

if __name__ == '__main__':
    main()
