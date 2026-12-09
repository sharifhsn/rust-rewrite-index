// Public GitHub metadata is fetched once from this site, on the first preview.
(() => {
  const source = document.currentScript.dataset.previewUrl;
  const directory = document.querySelector('main');
  const rows = document.getElementById('rows');
  const card = document.createElement('aside');
  card.id = 'repo-preview';
  card.className='Popover';
  const box=document.createElement('div');
  box.className='Popover-message Popover-message--no-caret';
  card.append(box);
  card.hidden = true;
  card.setAttribute('role','tooltip');
  document.body.append(card);
  let trigger = null, pinned = false, showTimer, hideTimer, request;
  const number = new Intl.NumberFormat('en-US');
  const calendar = new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});

  function repository(link) {
    if (link?.dataset.repo) return link.dataset.repo.toLowerCase();
    if (!link || link.hostname !== 'github.com') return null;
    const [owner, repo] = link.pathname.split('/').filter(Boolean);
    return owner && repo ? (owner + '/' + repo.replace(/\.git$/,'')).toLowerCase() : null;
  }
  function records() {
    if (!request) {
      request = fetch(source).then(response => {
        if (!response.ok) throw Error('Preview data unavailable');
        return response.json();
      }).then(data => {
        const result = new Map();
        for (const [key,value] of Object.entries(data)) {
          if (!value.created) continue;
          result.set(key,value);
          result.set(value.fullName.toLowerCase(),value);
        }
        return result;
      }).catch(() => { request = null; return new Map(); });
    }
    return request;
  }
  function el(tag,text,className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className=className;
    return node;
  }
  function age(iso) {
    const start = new Date(iso), today = new Date();
    let months = (today.getUTCFullYear()-start.getUTCFullYear())*12+today.getUTCMonth()-start.getUTCMonth();
    if (today.getUTCDate()<start.getUTCDate()) months--;
    if (months < 1) return 'under a month';
    const years = Math.floor(months/12);
    return years ? years+' year'+(years===1?'':'s') : months+' month'+(months===1?'':'s');
  }
  function fill(info) {
    const heading=el('div','','preview-heading');
    heading.append(icon('repo'),el('strong',info.fullName,'preview-name'));
    if (info.archived || info.fork) heading.append(el('small',info.archived ? 'Archived' : 'Fork','repo-label'));
    box.replaceChildren(heading);
    if (info.description) box.append(el('p',info.description,'preview-description'));
    const facts=el('div','','preview-metrics');
    for (const [symbol,label,value] of [['star','stars',info.stars],['repo-forked','forks',info.forks],['git-commit','commits',info.commits]]) {
      if (!Number.isInteger(value)) continue;
      const chip=el('span','');chip.append(icon(symbol),document.createTextNode(number.format(value)+' '+label));facts.append(chip);
    }
    box.append(facts);
    const list=document.createElement('dl');
    function field(label,value) {list.append(el('dt',label),el('dd',value));}
    field(info.ownerType==='Organization'?'Organization':'Owner',info.owner);
    field('Created on GitHub',calendar.format(new Date(info.created))+' ('+age(info.created)+')');
    if (info.branch) field('Default branch',info.branch);
    if (info.lastCommit) field('Latest branch commit',calendar.format(new Date(info.lastCommit)));
    if (info.language || info.license) field('Language / license',[info.language,info.license].filter(Boolean).join(' · '));
    box.append(list,el('small','GitHub snapshot · '+info.checked.slice(0,10),'preview-date'));
  }
  function icon(name) {
    const img=el('img','');img.src='/vendor/octicons/'+name+'.svg';img.alt='';img.width=img.height=16;return img;
  }
  function fillAlternatives(link,data) {
    const others=JSON.parse(link.dataset.alts);
    const list=el('div','','alt-stack');
    for (const other of others) {
      const info=data.get(other.repo);
      const item=el('article','','alt-card');
      const name=el('a',info ? info.fullName : other.name,'preview-name');
      name.href=other.url;
      const heading=el('div','','preview-heading');
      heading.append(icon('repo'),name);
      if (info?.archived) heading.append(el('small','Archived','repo-label'));
      item.append(heading);
      if (info) {
        if (info.description) item.append(el('p',info.description,'preview-description'));
        const facts=el('div','','preview-metrics');
        const star=el('span','');star.append(icon('star'),document.createTextNode(number.format(info.stars)));facts.append(star);
        for (const text of [info.language,info.lastCommit && 'updated '+calendar.format(new Date(info.lastCommit))]) if (text) facts.append(el('span',text));
        item.append(facts);
      } else {
        item.append(el('small',new URL(other.url).hostname.replace(/^www\./,''),'preview-date'));
      }
      list.append(item);
    }
    box.replaceChildren(list);
  }
  function fillOwner(link) {
    box.replaceChildren(el('strong','Verified upstream effort · '+link.dataset.owned,'preview-name'),
                        el('p',link.dataset.note,'preview-description'),el('small','Open the checkmark for the source.','preview-date'));
  }
  function place() {
    if (card.hidden || !trigger) return;
    const r=trigger.getBoundingClientRect(), margin=8;
    if (!trigger.isConnected || r.bottom<0 || r.top>innerHeight) { close(); return; }
    const left=Math.max(margin,Math.min(r.left,innerWidth-card.offsetWidth-margin));
    const below=r.bottom+6, above=r.top-card.offsetHeight-6;
    card.style.left=left+'px';
    card.style.top=Math.max(margin,Math.min(below+card.offsetHeight<=innerHeight-margin ? below : above,innerHeight-card.offsetHeight-margin))+'px';
  }
  function close() {
    clearTimeout(showTimer);clearTimeout(hideTimer);
    trigger?.removeAttribute('aria-describedby');
    if(trigger?.matches('[data-repo],[data-alts]')) trigger.setAttribute('aria-expanded','false');
    pinned=false;
    trigger=null;card.hidden=true;
  }
  function schedule(link,immediate=false) {
    const key=repository(link);
    if (!key && !link?.dataset.owned && !link?.dataset.alts) return;
    if (pinned && !immediate) return;
    clearTimeout(hideTimer);
    if (trigger===link && !card.hidden && !immediate) return;
    close(); trigger=link;
    showTimer=setTimeout(async()=>{
      if (link.dataset.alts) {
        const data=await records();
        if (trigger!==link || !link.isConnected) return;
        fillAlternatives(link,data);
      } else if (link.dataset.owned) {
        if (trigger!==link || !link.isConnected) return;
        fillOwner(link);
      } else {
        const info=(await records()).get(key);
        if (trigger!==link || !link.isConnected || !info) return;
        fill(info);
      }
      pinned=immediate;
      if (link.matches('[data-repo],[data-alts]')) link.setAttribute('aria-expanded','true');
      link.setAttribute('aria-describedby',card.id);
      card.hidden=false;
      place();
    },immediate ? 0 : 450);
  }
  function leave(event) {
    if (pinned || !trigger || trigger.contains(event.relatedTarget) || card.contains(event.relatedTarget)) return;
    clearTimeout(showTimer);
    clearTimeout(hideTimer);
    hideTimer=setTimeout(close,160);
  }
  directory.addEventListener('pointerover',e=>{if(e.pointerType!=='touch') schedule(e.target.closest('a,button[data-repo],button[data-alts]'));});
  directory.addEventListener('pointerout',e=>{if(trigger?.contains(e.target) && !trigger.matches(':focus-visible')) leave(e);});
  directory.addEventListener('focusin',e=>schedule(e.target.closest('a,button[data-repo],button[data-alts]')));
  directory.addEventListener('focusout',e=>{
    if(pinned && trigger?.contains(e.target) && !card.contains(e.relatedTarget)) close(); else leave(e);
  });
  document.addEventListener('click',event=>{
    const toggle=event.target.closest('button[data-repo],button[data-alts]');
    if (toggle) {
      if (pinned && trigger===toggle) close(); else schedule(toggle,true);
    } else if (pinned && !card.contains(event.target)) close();
  });
  card.addEventListener('pointerenter',()=>clearTimeout(hideTimer));
  card.addEventListener('pointerleave',leave);
  document.addEventListener('keydown',e=>{
    if (e.key==='Escape' && trigger) {
      e.preventDefault();
      close();
    }
  });
  window.addEventListener('resize',place);
  window.addEventListener('scroll',place,{passive:true});
  if (rows) new MutationObserver(()=>{if(trigger && !trigger.isConnected) close();}).observe(rows,{childList:true});
})();
