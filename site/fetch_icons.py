"""Fetch project logos into public/icons and record them in icons.json.

Usage: python3 site/fetch_icons.py SOURCES.json [--force]
SOURCES.json maps a project id to a logo URL (PNG, ICO, SVG, JPEG, WebP or GIF).
Each logo is rendered to a 48x48 transparent PNG by ffmpeg in a sandbox with no
network. Images that come out blank or a single flat colour are skipped.
"""
import concurrent.futures, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICONS = ROOT / 'public/icons'
INDEX = ROOT / 'icons.json'
MAX_BYTES = 3_000_000


def download(url):
    r = subprocess.run(['curl', '-sSLf', '--max-time', '20', '--max-filesize', str(MAX_BYTES),
                        '-A', 'Mozilla/5.0 (rust-rewrite-index logo fetch)', url],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError(f'download failed ({r.returncode})')
    return r.stdout


SANDBOX = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv', '--ro-bind', '/usr', '/usr',
           '--ro-bind', '/etc/alternatives', '/etc/alternatives', '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--symlink', 'usr/bin', '/bin',
           '--proc', '/proc', '--dev', '/dev']


def identicon(rgba):
    """GitHub's generated avatars are one flat colour on #f0f0f0 grey."""
    count = {}
    for i in range(0, len(rgba), 4):
        px = rgba[i:i + 3]
        count[px] = count.get(px, 0) + 1
    clusters = []
    for colour, n in sorted(count.items(), key=lambda x: -x[1]):
        for c in clusters:
            if sum(abs(x - y) for x, y in zip(c[0], colour)) <= 60:
                c[1] += n
                break
        else:
            clusters.append([colour, n])
    major = [c for c, n in clusters if n > 0.03 * len(rgba) / 4]
    return len(major) == 2 and any(sum(abs(x - 240) for x in c) <= 15 for c in major)


def render(data):
    """Rasterize untrusted image bytes to a 48x48 RGBA PNG inside bwrap."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'in'
        src.write_bytes(data)
        is_svg = b'<svg' in data[:4096].lower()
        args = ['-c:v', 'librsvg', '-width', '192', '-height', '192'] if is_svg else []
        size = 'scale=48:48:force_original_aspect_ratio=decrease:flags=lanczos,pad=48:48:(ow-iw)/2:(oh-ih)/2:color=0x00000000,format=rgba'
        cmd = [*SANDBOX, '--bind', tmp, '/work', 'ffmpeg', '-hide_banner', '-loglevel', 'error', *args, '-i', '/work/in',
               '-frames:v', '1', '-vf', size, '-y', '/work/out.png']
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
        out = Path(tmp) / 'out.png'
        raw = subprocess.run([*SANDBOX, '--bind', tmp, '/work', 'ffmpeg', '-hide_banner', '-loglevel', 'error',
                              '-i', '/work/out.png', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
                             check=True, capture_output=True, timeout=60).stdout
        alphas = {raw[i + 3] for i in range(0, len(raw), 4)}
        colours = {raw[i:i + 3] for i in range(0, len(raw), 4) if raw[i + 3] > 32}
        if not colours or (len(colours) == 1 and len(alphas) == 1):
            raise ValueError('blank or flat image')
        if all(sum(c) > 690 for c in colours):
            raise ValueError('white logo, invisible on the page')
        if identicon(raw):
            raise ValueError('GitHub default avatar')
        return out.read_bytes()


def fetch(item):
    pid, url = item
    try:
        data = download(url)
        return pid, url, hashlib.sha256(data).hexdigest(), render(data), None
    except Exception as e:  # report and move on; one bad logo must not stop the batch
        detail = getattr(e, 'stderr', b'') or b''
        return pid, url, None, None, (detail.decode(errors='replace').strip() or str(e))[:160]


def main():
    sources = json.loads(Path(sys.argv[1]).read_text())
    force = '--force' in sys.argv
    index = json.loads(INDEX.read_text())
    todo = [(k, v) for k, v in sources.items() if v and (force or k not in index)]
    failed = {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for pid, url, digest, png, err in pool.map(fetch, todo):
            if err:
                failed[pid] = f'{url}: {err}'
                continue
            (ICONS / f'{pid}.png').write_bytes(png)
            index[pid] = {'source': url, 'sha256': digest}
    INDEX.write_text(json.dumps(index, indent=2, ensure_ascii=False) + '\n')
    print(f'{len(todo) - len(failed)} added, {len(failed)} failed')
    for pid, why in failed.items():
        print(f'  {pid}: {why}')


if __name__ == '__main__':
    main()
