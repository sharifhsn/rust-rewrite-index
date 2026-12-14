"""Owner-side report intake. GitHub supplies facts, the reviewer can only select a bounded result."""
import base64, hashlib, json, os, re, subprocess, time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, quote, urlencode
import upstream

SLUG = re.compile(r'[A-Za-z0-9-]+/(?!\.{1,2}$)[A-Za-z0-9_.-]+')
KINDS = ('alternative', 'underway', 'implementation', 'native')
class Pending(Exception): pass
class Submitted(Pending): pass

def clean(s, n=400):
    return ' '.join(str(s or '').split())[:n]

def atomic(path, data):
    tmp = path.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def public(full, gh):
    if not isinstance(full,str) or not SLUG.fullmatch(full) or len(full)>140: raise ValueError('Invalid GitHub repository.')
    data = gh('repos/' + full)
    if data.get('private') is not False or data.get('visibility') != 'public':
        raise ValueError('Only public repositories can be indexed.')
    if not SLUG.fullmatch(data['full_name']): raise ValueError('Invalid canonical name.')
    return data

def evidence(meta, gh):
    full = meta['full_name']
    query = """query($o:String!, $n:String!){repository(owner:$o,name:$n){
      visibility defaultBranchRef{target{... on Commit {oid committedDate history{totalCount}}}}
      pullRequests(last:4,states:MERGED,orderBy:{field:UPDATED_AT,direction:ASC}){
        nodes{number title files(first:8){nodes{path}} reviews(last:3){nodes{state}}}}
    }}"""
    owner, name = full.split('/')
    repo = gh('graphql','-f','query='+query,'-f','o='+owner,'-f','n='+name)['data']['repository']
    if not repo or repo['visibility'] != 'PUBLIC': raise ValueError('Repository is unavailable.')
    head = (repo.get('defaultBranchRef') or {}).get('target')
    if not head: raise ValueError('Repository has no default branch commit.')
    url = 'https://github.com/' + full
    info = dict(fullName=full,url=url,stars=meta['stargazers_count'],forks=meta['forks_count'],
                branch=meta['default_branch'],lastCommit=head['committedDate'],commits=head['history']['totalCount'],
                owner=owner,ownerType=meta['owner']['type'],created=meta['created_at'],archived=meta['archived'],
                fork=meta['fork'],language=meta.get('language'),license=(meta.get('license') or {}).get('spdx_id'),
                checked=datetime.now(timezone.utc).isoformat(timespec='seconds'),description=clean(meta.get('description'),500))
    pr = None
    for change in reversed(repo['pullRequests']['nodes']):
        paths = [f['path'][:120] for f in change['files']['nodes']]
        if not any(p.endswith('.rs') and p.split('/')[-1]!='build.rs' for p in paths): continue
        pr = dict(url=url+'/pull/'+str(change['number']), title=clean(change['title'],160),
                  paths=paths, reviews=[r['state'] for r in change['reviews']['nodes']])
        break
    return info, head['oid'], pr

def token(s):
    return re.sub('[^a-z0-9]', '', s.lower())

def documentation(full,sha,name,gh):
    """One repository-only search, one pinned Markdown blob. Never fetch a submitted URL."""
    term=name if name and re.fullmatch(r'[\w.+-]{3,70}',name) else 'successor'
    query=urlencode({'q':f'repo:{full} "{term}" in:file','per_page':10})
    try:
        hits=gh('search/code?'+query)['items']
        paths=[h['path'] for h in hits if h.get('repository',{}).get('full_name','').lower()==full.lower()
               and h['path'].lower().endswith(('.md','.mdx','.rst')) and '..' not in h['path'].split('/')
               and not h['path'].lower().endswith(('readme.md','changelog.md'))]
        if not paths:return None
        path=min(paths,key=lambda p:next((i for i,t in enumerate(('introduc','comparison','migration','faq','overview'))
                                         if t in p.lower()),5))
        escaped=quote(path,safe='/')
        source=gh(f'repos/{full}/contents/{escaped}?ref={sha}')
        if source.get('type')!='file' or source['size']>500000:return None
        body=base64.b64decode(source['content']).decode('utf8','replace')
        hits=list(re.finditer(re.escape(term),body,re.I))
        if not hits:return None
        pos=min((m.start() for m in hits),key=lambda i:0 if re.search(r'alternative|successor|drop.in|compatible|rewrite',body[max(0,i-140):i+140],re.I) else 1)
        return dict(path=path,excerpt=body[max(0,pos-800):pos+1300])
    except (KeyError,RuntimeError,TypeError,ValueError):return None

def candidates(text, index, repo):
    # The agent cannot invent an upstream from a repository name.
    words = set(re.findall(r'[a-z0-9][a-z0-9.+_-]*', text.lower()))
    words |= {token(w) for w in words}
    result = []
    for p in index:
        if (p.get('g') or '').lower() == repo.lower(): continue
        keys = {p['i'],p['n'].lower(),(p.get('g') or '').split('/')[-1].lower()}
        if any(len(k)>=3 and (k in words or token(k) in words) for k in keys):
            result.append({'id':p['i'],'name':p['n']})
    result.sort(key=lambda x: -len(x['name']))
    return result[:40]

def prepare(rec, index, cats, gh):
    meta = public(rec['url'].removeprefix('https://github.com/').rstrip('/').removesuffix('.git'),gh)
    full = meta['full_name']
    if meta['archived'] or meta['fork']: raise ValueError('Archived repositories and forks require review.')
    info, sha, pr = evidence(meta,gh)
    try:
        readme = gh(f'repos/{full}/readme?ref={sha}')
        if readme.get('size',0)>500000: raise ValueError('README exceeds review budget.')
        text = base64.b64decode(readme['content']).decode('utf8','replace')[:9000]
    except (KeyError,RuntimeError):
        text = ''
    targets = {p['i']:p for p in index}
    by_repo = {p['g'].lower():p for p in index if p.get('g')}
    pid = rec.get('project')
    orig = rec.get('original') or {}
    if pid and pid not in targets: raise ValueError('The selected original is unknown.')
    if not isinstance(orig,dict) or (pid and orig): raise ValueError('Choose one original.')
    if rec['status']=='native' and (pid or orig): raise ValueError('Native projects have no separate original.')
    if orig and not orig.get('full_name'): raise ValueError('The original needs a GitHub repository.')
    original = None
    if orig:
        original = public(orig['full_name'],gh)
        pid = by_repo.get(original['full_name'].lower(),{}).get('i')
    if pid and not original:
        key = targets[pid].get('g')
        if key: original = public(key,gh)
    if original and original['full_name'].lower()==full.lower():
        raise ValueError('Use Rust-native for a project written in Rust.')
    if original and original['full_name'].lower() in by_repo:
        known = by_repo[original['full_name'].lower()]['i']
        if pid and pid!=known: raise ValueError('The original has more than one catalog identity.')
        pid = known
    if not pid and not original and rec['status'] not in ('auto','native'):
        raise ValueError('Select an original project.')
    selected = targets[pid]['n'] if pid else (original or {}).get('name')
    docs=origin=None
    automatic=not selected and rec['status']=='auto'
    current=info['description']+'\n'+text[:6200]
    if rec['status']!='native' and ((not selected and not upstream.claims(current)[0]) or
                                  (selected and selected.lower() not in current.lower())):
        docs=documentation(full,sha,selected,gh)
    sources=current+'\n'+(docs or {}).get('excerpt','')
    if automatic:
        origin=upstream.resolve(info,sha,sources,index,gh)
        if origin:
            original=public(origin['repo'],gh)
            canonical=original['full_name'].lower()
            if canonical==full.lower() or original['archived'] or not original.get('id'):
                raise ValueError('Original repository identity needs confirmation.')
            if origin.get('objects') and canonical!=origin['repo'].lower():
                raise ValueError('The original moved during source comparison.')
            origin['id']=original['id']
            known=by_repo.get(canonical) or by_repo.get(origin['repo'].lower())
            pid=known['i'] if known else None
            selected=known['n'] if known else original['name']
            if origin.get('excerpt'):
                docs=dict(path=origin['path'],revision=origin['revision'],excerpt=origin.pop('excerpt'))
    matches=[]
    if automatic and not selected:
        names,_=upstream.claims(sources)
        if names:
            # Do not replace an unknown named project with an incidental mention.
            matches=[{'id':p['i'],'name':p['n']} for p in index
                     if (p.get('g') or '').lower()!=full.lower() and names.keys() & {
                         p['n'].lower(),p['i'],(p.get('g') or '').lower().split('/')[-1]}]
            if len(matches)!=1:
                raise ValueError('The named original could not be verified. Confirm its public repository.')
        else:
            matches=candidates(sources,index,full)
    data = dict(repository=full,description=info['description'],language=info['language'],
                requested=rec['status'],original=selected,original_repo=(original or {}).get('full_name'),
                candidates=matches,categories=cats,reporter_hint=clean(rec.get('note')),sample=pr,documentation=docs,readme=text[:6200])
    if origin:
        data['attribution']=dict(method=origin['method'],matching_paths=sorted(origin.get('objects',{})))
        data['readme']=text[:4800]+'\n'+text[-800:] if len(text)>5600 else text
    return dict(data=data, info=info, sha=sha, pid=pid, original=(original or {}).get('full_name'),origin=origin)

def checked(rec, index, cats, gh, state, number, dry=False):
    # One immutable request per issue version. Re-polling does not re-fetch or dispatch.
    key=str(number)+'-'+hashlib.sha256(json.dumps(rec,sort_keys=True).encode()).hexdigest()[:20]
    directory=state/'intake'
    inbox=directory/'pending'
    ready=directory/'results'/(key+'.json')
    request=inbox/(key+'.json')
    if not ready.exists():
        if request.exists() and time.time()-request.stat().st_mtime>86400:
            raise ValueError('The review queue has been waiting for a day.')
        if not request.exists():
            packet=prepare(rec,index,cats,gh)
            if dry: raise Submitted('Dry run checked the public sources. No model dispatched.')
            inbox.mkdir(mode=0o700,parents=True,exist_ok=True)
            atomic(request,packet)
            raise Submitted('Queued for review.')
        raise Pending('Awaiting bounded review.')
    response=json.loads(ready.read_text())
    if response.get('state')=='running' and time.time()-response['started']<300: raise Pending('Review running.')
    if response.get('state')!='complete': raise ValueError('Automatic assessment unavailable. Check the source manually.')
    packet=response['packet']
    d=packet['data']
    answer=response['assessment']
    kind=answer.get('status')
    if kind not in KINDS or answer.get('supported') is not True:
        raise ValueError('Public evidence does not establish the relationship.')
    if rec['status'] not in ('auto',kind): raise ValueError('The evidence and the submitted relationship disagree.')
    if kind=='native':
        if rec['status']!='native' or d['language']!='Rust': raise ValueError('Confirm Rust-native explicitly.')
        packet['original']=d['repository']
    elif not d['original']:
        pid=answer.get('project')
        if not any(c['id']==pid for c in d['candidates']): raise ValueError('The original project is unclear.')
        packet['pid']=pid
    if kind!='native':
        excerpt=clean(answer.get('evidence'),350)
        sources=[d['description'],d['readme'],(d.get('documentation') or {}).get('excerpt','')]
        if len(excerpt)<12 or not any(excerpt in clean(source,10000) for source in sources):
            raise ValueError('No matching first-party description or README passage.')
        target=next((p for p in index if p['i']==packet['pid']),{})
        if kind=='implementation' and not re.search(r'compatib|drop[- ]in|protocol|interoperab|conform|parity|specification',' '.join(sources[:2]),re.I):
            raise ValueError('No explicit evidence of interface compatibility.')
        names=[target.get('n'),target.get('i'),d.get('original'),(d.get('original_repo') or '').split('/')[-1]]
        if packet.get('origin'):
            names.append(packet['origin']['repo'].split('/')[-1])
        if not any(n and len(token(n))>=2 and re.search(r'(?<![a-z0-9])'+re.escape(n)+r'(?![a-z0-9])',excerpt,re.I) for n in names):
            raise ValueError('The cited passage does not identify the original.')
    note=clean(answer.get('note'))
    if not note or not isinstance(answer.get('note'),str) or '://' in note:
        raise ValueError('Missing or invalid scope note.')
    return packet,kind,note,answer.get('category')

def project(meta, cats, category, index, credit):
    if category not in cats: raise ValueError('The original needs a category.')
    summary=clean(meta.get('description'),300)
    if not summary: raise ValueError('The original needs a summary.')
    name=meta['name']
    if any(p['n'].casefold()==name.casefold() for p in index): raise ValueError('Project name already taken.')
    pid=next((k for k in (name.lower(),meta['full_name'].lower().replace('/','-'))
              if re.fullmatch(r'[a-z0-9][a-z0-9.+-]{0,63}',k) and '--' not in k
              and all(p['i']!=k for p in index)),None)
    if not pid: raise ValueError('No unique project id.')
    result=dict(project=pid,name=name,category=category,summary=summary,repo='https://github.com/'+meta['full_name'],**credit)
    home=meta.get('homepage') or ''
    if home.startswith('https://') and urlsplit(home).hostname not in ('github.com','www.github.com'):
        result['upstream']=home
    return result

def logo(tree, pid, meta, sandbox):
    """Optional project-owned GitHub mark. No personal avatars or arbitrary image URLs."""
    owner=meta['owner']
    if owner['type']!='Organization' or token(owner['login'])!=token(meta['name']): return {}
    if not isinstance(owner['id'],int): return {}
    path='site/icons.json'
    icons=json.loads((tree/path).read_text())
    if pid in icons: return {}
    url=f"https://avatars.githubusercontent.com/u/{owner['id']}?v=4"
    try:
        r=subprocess.run(['/usr/bin/curl','-q','-fsS','--max-time','6','--max-filesize','500000',url],
                         capture_output=True,timeout=8)
        if r.returncode or not r.stdout.startswith((b'\x89PNG',b'\xff\xd8\xff')): return {}
        (tree/'mark.img').write_bytes(r.stdout)
        # Decode only inside the same credential-free network namespace as the build.
        cmd=['/usr/bin/ffmpeg','-nostdin','-loglevel','error','-threads','1','-i','mark.img','-frames:v','1',
             '-vf','scale=48:48,format=rgba','-y','render.png']
        if sandbox(tree,cmd,timeout=12,image=True)[0]: return {}
        script="""import sys,subprocess
sys.path.insert(0,'site')
from fetch_icons import identicon
raw=subprocess.check_output(['ffmpeg','-loglevel','error','-i','render.png','-f','rawvideo','-pix_fmt','rgba','-'])
pixels={raw[i:i+3] for i in range(0,len(raw),4) if raw[i+3]>32}
if len(raw)!=48*48*4 or len(pixels)<2 or all(sum(p)>690 for p in pixels) or identicon(raw): sys.exit(1)
"""
        if sandbox(tree,['/usr/bin/python3','-c',script],timeout=12,image=True)[0]: return {}
        image=tree/'render.png'
        if image.is_symlink() or not image.is_file() or image.stat().st_size>30000:return {}
        png=image.read_bytes()
        if not png.startswith(b'\x89PNG\r\n\x1a\n'):return {}
    except (OSError,subprocess.TimeoutExpired):return {}
    icons[pid]=dict(source=url,sha256=hashlib.sha256(r.stdout).hexdigest())
    return {path:encode(icons),f'site/public/icons/{pid}.png':png}

def encode(obj,indent=2,ascii=False,sort=False):
    return (json.dumps(obj,ensure_ascii=ascii,indent=indent,sort_keys=sort)+'\n').encode()

def enrich(tree,pid,packet,original,gh,sandbox,number):
    result={}
    info=packet['info']
    path='site/stars.json'
    stars=json.loads((tree/path).read_text())
    def update(data):
        key=data['fullName'].lower()
        if stars.get(key,{}).get('checked','') < data['checked']:stars[key]=data
    update(info)
    if original:
        if original['full_name'].lower()!=info['fullName'].lower():update(evidence(original,gh)[0])
        key='site/language-tags.json'
        tags=json.loads((tree/key).read_text())
        if not tags.get(pid) and original.get('language'):
            tags[pid]=[[original['language'],'Primary language of '+original['full_name']+' on GitHub']]
            result[key]=encode(tags,1)
        result.update(logo(tree,pid,original,sandbox))
    result[path]=encode(stars,1,True,True)
    sources={'project':pid,'url':info['url'],'revision':packet['sha'],'issue':number}
    if packet.get('origin'):
        sources['origin']=packet['origin']
        if packet['origin']['revision']!=packet['sha']:
            sources['reviewed_revision']=packet['sha']
            sources['revision']=packet['origin']['revision']
    if packet['data'].get('documentation'):sources['document']=packet['data']['documentation']['path']
    if packet['data']['sample']:sources['pull']=packet['data']['sample']['url']
    result[f'site/research/reports/{number}.json']=encode(sources)
    return result
