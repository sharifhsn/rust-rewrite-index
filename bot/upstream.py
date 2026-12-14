"""Resolve an unindexed original from public first-party attribution, never a model URL."""
import base64
import json
import re
from urllib.parse import urlencode

# Match the target of a relationship, not arbitrary dependencies in the README.
REPO = r'[a-z0-9-]+/(?!\.{1,2}(?:/|$))[a-z0-9_.-]+'
RELATION = re.compile(
    r'\b(?:re-?write|port|re-?implementation|clone|alternative|replacement|successor)'
    r'\s+(?:of|to|for)\s+(?:the\s+)?(?:original\s+)?[ *_\x60<]*'
    r'(?:\[[^\]\n]{1,90}\]\(\s*)?'
    r'(?:(?:https://(?:www\.)?github\.com/)?(?P<repo>'+REPO+r')(?=[\s/)\]#?,>\x60]|$)'
    r'|(?P<name>[a-z0-9][a-z0-9._+-]{1,79}))', re.I | re.ASCII)
SHA = re.compile('[a-f0-9]{40}')
CODE = {'src','source','lib','core','packages','app','engine'}
PROOF = {'models','tests','test','include','resources','assets','build.xml','CMakeLists.txt',
         'configure.ac','pom.xml','package.json','Makefile','build.gradle','go.mod'}

def claims(text):
    text = re.sub(r'\x60\x60\x60.*?\x60\x60\x60', '', text, flags=re.S)
    names, refs = {}, {}
    for m in RELATION.finditer(text):
        ref=m['repo']
        if ref:
            ref=re.sub(r'\.git$', '', ref.rstrip('.'), flags=re.I)
            if not re.fullmatch(REPO,ref,re.I|re.ASCII):continue
            refs[ref.lower()]=ref
        name=(ref.split('/')[1] if ref else m['name']).rstrip('.')
        if name.lower() in ('a','an','the','this','its','that','rust','existing','original','project','library','https','http'):
            continue
        names[name.lower()]=name
    # Handle "rewrite of Foo (https://github.com/owner/foo)" and reference
    # links, but never treat an unrelated dependency as an original.
    for m in re.finditer(r'https://(?:www\.)?github\.com/('+REPO+r')(?=[\s/)\]#?,>\x60]|$)', text, re.I|re.ASCII):
        ref=re.sub(r'\.git$', '', m[1].rstrip('.'), flags=re.I)
        if ref.split('/')[1].lower() in names:refs[ref.lower()]=ref
    return names,refs

def first_readme(full, sha, count, gh):
    if not 1<count<=10000:return None
    commits=gh(f'repos/{full}/commits?sha={sha}&per_page=1&page={count}')
    if not commits or commits[0].get('parents')!=[]:return None
    earliest=commits[0]['sha']
    if not SHA.fullmatch(earliest):return None
    try:
        source=gh(f'repos/{full}/readme?ref={earliest}')
    except RuntimeError as exc:
        if '404' in str(exc):return None
        raise
    if source.get('size',0)>500000:return None
    text=base64.b64decode(source['content']).decode('utf8','replace')[:2400]
    return dict(revision=earliest,path=source.get('path','README.md'),excerpt=text)

def tree_match(full, sha, name, gh):
    """One exact-name shortlist and a single batched read of top-level Git objects."""
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.+-]{2,79}',name):return None
    query=urlencode({'q':f'{name} in:name fork:true is:public','per_page':10})
    result=gh('search/repositories?'+query)
    if result.get('incomplete_results'):return None
    names=[r['full_name'] for r in result['items']
           if r.get('private') is False and not r.get('archived') and
           r['name'].casefold()==name.casefold() and r['full_name'].lower()!=full.lower()
           and re.fullmatch(REPO,r['full_name'],re.I|re.ASCII)][:10]
    if not names:return None
    fields=[]
    for i,repo in enumerate([full,*names]):
        owner,slug=repo.split('/')
        ref='object(oid:'+json.dumps(sha)+')' if not i else 'defaultBranchRef{target'
        fields.append(f'r{i}:repository(owner:{json.dumps(owner)},name:{json.dumps(slug)})'
                      '{visibility nameWithOwner isArchived revision:'+ref+
                      '{... on Commit{oid tree{entries{name oid type}}}}'+('}' if i else '')+'}')
    data=gh('graphql','-f','query=query {'+' '.join(fields)+'}')['data']
    matches=[]
    for i,repo in enumerate([full,*names]):
        r=data.get(f'r{i}')
        if not r or r['visibility']!='PUBLIC' or r['nameWithOwner'].lower()!=repo.lower():return None
        rev=r['revision']['target'] if i else r['revision']
        if not rev or not SHA.fullmatch(rev['oid']):return None
        objects={o['name']:o['oid'] for o in rev['tree']['entries']
                 if (o['type']=='tree' and o['name'] in CODE|PROOF or
                     o['type']=='blob' and o['name'] in PROOF) and SHA.fullmatch(o['oid'])}
        if not i:
            if rev['oid']!=sha:return None
            initial=objects
            continue
        if r['isArchived']:continue
        shared={k:v for k,v in objects.items() if initial.get(k)==v}
        if CODE.intersection(shared) and PROOF.intersection(shared) and len(set(shared.values()))>=2:
            matches.append(dict(repo=repo,upstream_revision=rev['oid'],objects=shared))
    if len(matches)>1:raise ValueError('Several original repositories share the same source. Confirm the upstream.')
    return matches[0] if matches else None

def resolve(info,sha,text,index,gh):
    names,refs=claims(text)
    full=info['fullName']
    refs.pop(full.lower(),None)
    if len(refs)>1 or len(names)>1:
        raise ValueError('Multiple possible originals. Confirm the upstream.')
    if refs:
        repo=next(iter(refs.values()))
        return dict(repo=repo,method='direct-link',revision=sha)
    if len(names)!=1:return None
    current=next(iter(names))
    # An indexed original is already handled by the normal evidence path.
    if any(current in (p['i'],p['n'].lower(),(p.get('g') or '').split('/')[-1].lower()) for p in index):
        return None
    history=first_readme(full,sha,info['commits'],gh)
    if not history:return None
    old,links=claims(history['excerpt'])
    links.pop(full.lower(),None)
    if len(old)!=1 or len(links)>1:return None
    previous=next(iter(old))
    # A renamed port may have dropped a prefix, but a wholly different
    # historical attribution is not enough to override current documentation.
    if previous!=current and not (len(current)>=4 and previous.endswith(current)):return None
    if links:
        match=dict(repo=next(iter(links.values())),method='historical-link')
    else:
        match=tree_match(full,history['revision'],old[previous],gh)
        if not match:return None
        match['method']='shared-source'
    return dict(**match,**history)
