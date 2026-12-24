(async () => {
  const dataUrl = document.currentScript.dataset.directory;
  // Filters used before the rows arrive are applied once they do.
  const early = new Map();
  const remember = e => {
    if (e.target.matches('input,select')) early.set(e.target, e.target.type === 'checkbox' ? e.target.checked : e.target.value);
  };
  const directory = document.querySelector('#directory');
  for (const type of ['input','change']) directory.addEventListener(type, remember);
  const data = await (await fetch(dataUrl)).json();
  for (const type of ['input','change']) directory.removeEventListener(type, remember);
  const search = document.querySelector('#query');
  const category = document.querySelector('#category');
  const includeAI = document.querySelector('#include-ai');
  const status = document.querySelector('#status');
  const body = document.querySelector('#rows');
  const reset = document.querySelector('#clear');
  const previous = document.querySelector('#previous');
  const next = document.querySelector('#next');
  const table = body.closest('table');
  const frame = table.parentElement;
  const coverageToggle = document.getElementById('show-coverage');
  const params = new URLSearchParams(location.search);
  const lanes = [...document.querySelectorAll('[data-lane]')];
  const requestedLane = params.get('lane');
  includeAI.checked = params.get('include_ai') === '1';
  const hasExplicitFilter = params.has('status') || params.has('category') || params.has('q');
  let lane = lanes.some(a => a.dataset.lane === requestedLane) ? requestedLane : hasExplicitFilter ? 'all' : 'next';
  const sort = document.querySelector('#sort');
  const headers = [...document.querySelectorAll('[data-sort-by]')];
  const languageBoxes = [...document.querySelectorAll('[data-language]')];
  const languageNames = new Set(languageBoxes.map(box=>box.value));
  const languages = new Set(params.getAll('lang').filter(name=>languageNames.has(name)));
  const columnBoxes = [...document.querySelectorAll('[data-column]')];
  const columnKeys = columnBoxes.map(box=>box.value);
  let savedColumns = '';
  try { savedColumns = localStorage.getItem('riir.columns') || ''; } catch {}
  const columns = new Set((params.get('cols') ?? savedColumns).split(',').filter(key=>columnKeys.includes(key)));
  const hotSort = 'release-desc';
  const defaultSort = () => lane === 'hot' ? hotSort : 'original-desc';
  if (params.get('sort') === hotSort) lane = 'hot';
  sort.value = [...sort.options].some(o => o.value === params.get('sort')) ? params.get('sort') : defaultSort();
  if (columnKeys.includes(sort.value.split('-')[0])) columns.add(sort.value.split('-')[0]);
  search.value = params.get('q') || '';
  function select(control, key) {
    const value = params.get(key);
    if ([...control.options].some(o => o.value === value)) control.value = value;
  }
  select(category, 'category');
  if (data.rows.some(p => p.ai && p.cat === category.value)) includeAI.checked = true;
  select(status, 'status');
  let page = Math.max(1, Number.parseInt(params.get('page'), 10) || 1);
  const limit = 30;
  const make = (name, value) => {
    const node = document.createElement(name);
    node.textContent = value;
    return node;
  };
  function anchor(url, text) {
    const a = make('a', text);
    a.href = url;
    return a;
  }
  function addStars(node, repo) {
    const stats = data.stars[repo];
    if (!stats) return;
    const count = stats.stars.toLocaleString('en-US');
    const a = anchor(stats.url + '/stargazers', '★' + stats.short);
    a.className = 'starcount';
    a.title = repo + ' · ' + count + ' GitHub stars · checked ' + stats.checked.slice(0,10);
    a.setAttribute('aria-label', a.title);
    node.append(a);
  }
  function addEffort(node, effort, project) {
    node.append(anchor(effort.url, effort.name));
    if (effort.owner) {
      const badge=anchor('/projects/'+encodeURIComponent(project.id)+'/#owner-'+project.anchor,'');
      badge.className='owner-badge';badge.dataset.owned=effort.owner.maintainer;badge.dataset.note=effort.owner.note;
      badge.title='Verified upstream effort · '+effort.owner.maintainer+'. '+effort.owner.note;
      badge.setAttribute('aria-label',badge.title);badge.append(make('span',''));node.append(badge);
    }
    if (lane !== 'hot' || !project.hot.stargazers) addStars(node, effort.repo);
    if (lane === 'hot') {
      const release = project.hot;
      const links = make('small', '');
      links.className = 'release-links';
      links.append(anchor(release.url, release.version + ' · ' + release.released));
      if (release.post) {
        const post = anchor(release.post, release.likes.toLocaleString('en-US') + ' likes on X');
        post.title = 'Likes on ' + release.observed;
        links.append(post);
      }
      if (release.stargazers) {
        const stars = anchor(release.stargazers, release.stars.toLocaleString('en-US') + ' stars');
        stars.title = 'Repository created ' + release.created + ' · Stars on ' + release.observed;
        links.append(stars);
      }
      node.append(links);
    }
    const others=effort.others||[];
    if (others.length) {
      const more=make('button','+'+others.length);
      more.type='button';more.className='more-alts';more.dataset.alts=JSON.stringify(others);
      more.setAttribute('aria-expanded','false');
      more.setAttribute('aria-label',others.length+' more: '+others.map(o=>o.name).join(', '));
      node.append(more);
    }
  }
  function tagCell(tags) {
    const td = make('td',''), list = make('div','');
    list.className = 'languages';
    for (const [name,source] of tags) {
      const chip = make('button','');
      chip.type='button';
      chip.dataset.lang=name;
      chip.setAttribute('aria-pressed',String(languages.has(name)));
      chip.className = 'langtag';
      chip.title = 'Filter by ' + name + ' · ' + source;
      if (data.marks[name]) {
        const mark = document.createElement('img');
        mark.src = '/languages/' + data.marks[name] + '.svg';
        mark.width = mark.height = 17;
        mark.alt = '';
        chip.append(mark);
      }
      chip.append(make('span',name));
      list.append(chip);
    }
    td.append(list);
    return td;
  }
  function attribute(p,field) {
    const effort=p.effort;
    const original=data.stars[p.original], rust=data.stars[effort?.repo];
    switch (field) {
      case 'release': return p.hot?.released;
      case 'coverage': return effort?.coverage?.checked;
      case 'original': return original?.stars;
      case 'rust': return rust?.stars;
      case 'attempts': return p.attempts;
      case 'rustCommits': return rust?.commits;
      case 'originalUpdated': return original?.updated || undefined;
      case 'rustUpdated': return effort?.updated || undefined;
    }
  }
  function enableSortedColumn() {
    const field=sort.value.split('-')[0];
    if (columnKeys.includes(field)) columns.add(field);
  }
  function saveColumns() {
    try { localStorage.setItem('riir.columns',[...columns].join(',')); } catch {}
  }
  function sortRows(filtered) {
    if (sort.value === 'index') return;
    const [field, direction] = sort.value.split('-');

    filtered.sort((a,b) => {
      const x = attribute(a,field), y = attribute(b,field);
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      const comparison=x<y ? -1 : x>y ? 1 : 0;
      return direction === 'asc' ? comparison : -comparison;
    });
  }
  // Keep the project, status and tags visible. Extra attributes that would squeeze
  // them out become labeled fields underneath the same project.
  const extraWidth = {coverage:225, originalUpdated:110, rustUpdated:110, attempts:85, rustCommits:95};
  const columnLabel = key => columnBoxes.find(box=>box.value===key).closest('label').textContent.trim();
  function layoutColumns() {
    const width = frame.clientWidth;
    const compact = width < 610, medium = width < 850;
    table.dataset.layout = compact ? 'compact' : medium ? 'medium' : 'wide';
    const base = compact ? ['1.4fr','.85fr','.9fr'] : medium
      ? ['30px','1.35fr','1.15fr','1fr','.76fr']
      : ['32px','1.4fr','1.2fr','1fr','1fr','.78fr'];
    let available = width - (compact ? 610 : medium ? 570 : 835);
    const inline = [], folded = [];
    for (const key of columnKeys) {
      if (!columns.has(key)) continue;
      if (available >= extraWidth[key]) {
        inline.push(key); available -= extraWidth[key]; base.push(extraWidth[key]+'px');
      } else folded.push(key);
    }
    table.style.setProperty('--row-tracks',base.map(v=>v.endsWith('fr') ? 'minmax(0,'+v+')' : v).join(' '));
    for (const th of table.querySelectorAll('th[data-extra]')) th.hidden=!inline.includes(th.dataset.extra);
    return {inline, folded};
  }
  function metric(p,key) {
    if (key !== 'coverage') {
      const value=attribute(p,key);
      return document.createTextNode(value==null ? '—' : typeof value==='number' ? value.toLocaleString('en-US') : value);
    }
    const shown=p.scope, check=p.effort?.coverage;
    if (!check) return make('span',shown==='underway' ? 'Not measured yet' : '—');
    const value=make('div','');
    value.className='coverage-value';
    value.append(anchor('/projects/'+encodeURIComponent(p.id)+'/#'+check.anchor,check.brief));
    if (check.gap) value.append(make('small',check.gap));
    return value;
  }
  function matchesLane(project, key, today) {
    if (key === 'hot') {
      if (!project.hot) return false;
      const age = today - Date.parse(project.hot.released);
      return age >= 0 && age < 90 * 86400000;
    }
    return key === 'all' || key === project.lane || (key === 'next' && ['red','yellow'].includes(project.lane));
  }
  function render(updateUrl) {
    const today = Date.now();
    document.querySelector('#hot-info').hidden = lane !== 'hot';
    const q = search.value.trim().toLowerCase();
    const source = lane === 'hot' ? data.hotRows : data.rows;
    const filtered = source.filter(p =>
      (includeAI.checked || !p.ai) &&
      matchesLane(p, lane, today) &&
      (!languages.size || p.tags.some(([name])=>languages.has(name))) &&
      (!q || p.terms.includes(q)) &&
      (!category.value || category.value === p.cat) &&
      (!status.value || p.scope === status.value || (status.value === 'wins' && ['ported','implementation'].includes(p.scope)) || (status.value === 'audited' && p.reviewed) || (status.value === 'ranked' && p.audited) || (status.value === 'measured' && p.measured)));
    const eligible = data.rows.filter(p => includeAI.checked || !p.ai);
    for (const a of lanes) {
      const key=a.dataset.lane;
      const candidates = key === 'hot' ? data.hotRows.filter(p => includeAI.checked || !p.ai) : eligible;
      const count=candidates.filter(p=>matchesLane(p, key, today)).length;
      if (key === 'hot') a.hidden = false;
      a.querySelector('span').textContent=count;
    }
    sortRows(filtered);
    for (const box of languageBoxes) box.checked=languages.has(box.value);
    for (const box of columnBoxes) box.checked=columns.has(box.value);
    const layout=layoutColumns();
    coverageToggle?.setAttribute('aria-pressed',String(columns.has('coverage')));
    if (coverageToggle) coverageToggle.textContent=columns.has('coverage') ? 'Hide coverage' : 'Show coverage';
    document.querySelector('#lang-menu summary').textContent=languages.size ? 'Languages ('+languages.size+')' : 'Languages';
    document.querySelector('#column-menu summary').textContent=columns.size ? 'Columns ('+columns.size+')' : 'Columns';
    const chips=document.querySelector('#language-chips');
    chips.replaceChildren(...[...languages].map(name=>{
      const chip=make('button',name+' ×');
      chip.type='button'; chip.dataset.remove=name;
      chip.setAttribute('aria-label','Remove '+name+' filter');
      return chip;
    }));
    for (const button of headers) {
      const active = sort.value.startsWith(button.dataset.sortBy + '-');
      const ascending = sort.value.endsWith('-asc');
      const heading = button.closest('th');
      if (active) heading.setAttribute('aria-sort',ascending ? 'ascending' : 'descending');
      else heading.removeAttribute('aria-sort');
      button.querySelector('span').textContent = active ? (ascending ? '↑' : '↓') : '↕';
    }
    for (const a of lanes) {
      if (lane === a.dataset.lane) a.setAttribute('aria-current','true');
      else a.removeAttribute('aria-current');
    }
    const pages = Math.max(1, Math.ceil(filtered.length / limit));
    page = Math.min(pages, page);
    const start = (page - 1) * limit;
    body.replaceChildren();
    for (const [index,p] of filtered.slice(start, start + limit).entries()) {
      const tr = document.createElement('tr');
      const name = document.createElement('td');
      const a = make('a', '');
      a.className = 'projectlink';
      const slot = make('span','');
      slot.className = 'markslot';
      slot.setAttribute('aria-hidden','true');
      if (p.icon) {
        const img = document.createElement('img');
        img.src = '/icons/' + encodeURIComponent(p.id) + '.png';
        img.width = img.height = 22;
        img.alt = '';
        slot.append(img);
      }
      a.append(slot, make('span', p.name));
      a.href = p.upstream;
      const project = make('div','');
      project.className = 'project-cell';
      project.append(a);
      addStars(project,p.original);
      name.append(project);
      const st = document.createElement('td');
      const shown = p.scope;
      if (p.effort) {
        const compact = make('small', '');
        addEffort(compact,p.effort,p);
        compact.className = 'compact-effort';
        name.append(compact);
      }
      const label = make('span', data.labels[shown]);
      label.className = 'tag s-' + shown;
      const record = anchor('/projects/' + encodeURIComponent(p.id) + '/#'+p.anchor, '');
      record.className = 'record-link';
      record.setAttribute('aria-label',p.name + ' research record');
      record.append(label);
      st.append(record);
      if (shown==='searched') {
        const claim=anchor('/projects/'+encodeURIComponent(p.id)+'/#contribute','Add rewrite');
        claim.className='claim-link';
        claim.setAttribute('aria-label','Add a Rust rewrite of '+p.name);
        st.append(claim);
      }
      const effort = make('td',p.effort ? '' : '—');
      if (p.effort) addEffort(effort,p.effort,p);
      const number = make('td', start + index + 1);
      number.className = 'rownum';
      const rowlink = anchor('/projects/' + encodeURIComponent(p.id) + '/', '');
      rowlink.className = 'rowlink';
      rowlink.setAttribute('aria-label', p.name + ' page');
      name.append(rowlink);
      tr.className = 'rowlinked';
      tr.dataset.project=p.id;tr.dataset.attempt=p.anchor;
      tr.append(number, name, effort, st, make('td',p.cat), tagCell(p.tags));
      for (const key of layout.inline) {
        const cell=make('td','');
        cell.dataset.metric=key; cell.append(metric(p,key)); tr.append(cell);
      }
      if (layout.folded.length) {
        const cell=make('td',''), fields=make('dl','');
        cell.className='folded-cell'; cell.setAttribute('aria-label','Additional project attributes');
        for (const key of layout.folded) {
          const group=make('div',''), val=make('dd','');
          group.dataset.metric=key; val.append(metric(p,key));
          group.append(make('dt',columnLabel(key)),val); fields.append(group);
        }
        cell.append(fields); tr.append(cell);
      }
      body.append(tr);
    }
    document.querySelector('#empty').hidden = filtered.length > 0;
    document.querySelector('#result').textContent = filtered.length
      ? (start + 1) + '–' + Math.min(start + limit, filtered.length) + ' of ' + filtered.length
      : '';
    document.querySelector('#page').textContent = 'Page ' + page + ' of ' + pages;
    previous.disabled = page <= 1;
    next.disabled = page >= pages;
    reset.hidden = !(q || category.value || status.value || languages.size || includeAI.checked || lane !== 'next' || sort.value !== defaultSort());
    if (updateUrl) {
      const url = new URL(location.href);
      url.search = '';
      for (const [key, value] of Object.entries({lane,sort:sort.value === defaultSort() ? '' : sort.value,q:search.value.trim(),category:category.value,status:status.value,include_ai:includeAI.checked ? '1' : '',page:page > 1 ? page : ''})) {
        if (value) url.searchParams.set(key, value);
      }
      for (const lang of [...languages].sort()) url.searchParams.append('lang',lang);
      if (columns.size) url.searchParams.set('cols',[...columns].join(','));
      url.hash = 'directory';
      history.replaceState(null, '', url);
    }
  }
  function toggleLanguage(name) {
    if (languages.has(name)) languages.delete(name); else languages.add(name);
    page=1;render(true);
  }
  body.addEventListener('click',e=>{
    const chip=e.target.closest('[data-lang]');
    if (!chip) return;
    const key=chip.dataset.lang;
    toggleLanguage(key);
    const replacement=[...body.querySelectorAll('[data-lang]')].find(el=>el.dataset.lang===key);
    (replacement || document.querySelector('#lang-menu summary')).focus({preventScroll:true});
  });
  for (const box of languageBoxes) box.addEventListener('change',()=>toggleLanguage(box.value));
  document.querySelector('#language-chips').addEventListener('click',e=>{
    const chip=e.target.closest('[data-remove]');
    if (chip) {toggleLanguage(chip.dataset.remove);document.querySelector('#lang-menu summary').focus({preventScroll:true});}
  });
  coverageToggle?.addEventListener('click',()=>columnBoxes.find(box=>box.value==='coverage').click());
  for (const box of columnBoxes) box.addEventListener('change',()=>{
    if (box.checked) columns.add(box.value);
    else {
      columns.delete(box.value);
      if (sort.value.startsWith(box.value+'-')) { sort.value=defaultSort(); page=1; }
    }
    saveColumns();render(true);
  });
  const menus=[...document.querySelectorAll('.table-menu')];
  document.addEventListener('click',e=>{for (const menu of menus) if (!menu.contains(e.target)) menu.open=false;});
  document.addEventListener('keydown',e=>{if(e.key==='Escape') for (const menu of menus) if(menu.open){menu.open=false;menu.querySelector('summary').focus();}});
  for (const a of lanes) {
    a.addEventListener('click', e => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      lane = a.dataset.lane;
      status.value = '';
      sort.value = defaultSort();
      page = 1;
      render(true);
    });
  }
  for (const button of headers) {
    button.addEventListener('click', () => {
      const field = button.dataset.sortBy;
      sort.value = sort.value === field + '-desc' ? field + '-asc' : field + '-desc';
      page = 1;
      render(true);
    });
  }
  for (const control of [search, category, status, sort, includeAI]) {
    control.addEventListener(control === search ? 'input' : 'change', () => {
      if (control === sort) {
        if (sort.value === hotSort) {
          lane = 'hot';
          status.value = '';
        }
        enableSortedColumn();
        saveColumns();
      }
      if (control === category && data.rows.some(p => p.ai && p.cat === category.value)) includeAI.checked = true;
      if (control === status && status.value) {
        const group = data.statusLanes[status.value];
        if (lane === 'hot' && group !== 'yellow') {
          lane = 'all';
          sort.value = defaultSort();
        } else if (lane !== 'hot' && lane !== group && !(lane === 'next' && ['red','yellow'].includes(group))) {
          lane = 'all';
        }
      }
      page = 1;
      render(true);
    });
  }
  reset.addEventListener('click', () => {
    search.value = category.value = status.value = ''; includeAI.checked = false; languages.clear(); lane = 'next'; sort.value = defaultSort(); page = 1; render(true); search.focus();
  });
  for (const [button, step] of [[previous,-1],[next,1]]) {
    button.addEventListener('click', () => {
      page += step; render(true); document.querySelector('#directory').scrollIntoView();
    });
  }
  document.addEventListener('keydown', e => {
    if (e.key === '/' && !e.altKey && !e.metaKey && !e.ctrlKey && !['INPUT','SELECT','TEXTAREA'].includes(document.activeElement.tagName)) {
      e.preventDefault(); search.focus();
    }
  });
  let layoutWidth=frame.clientWidth;
  new ResizeObserver(()=>{
    if (frame.clientWidth===layoutWidth) return;
    layoutWidth=frame.clientWidth;
    render(false);
  }).observe(frame);
  render(false);
  for (const [control, value] of early) {
    const key = control.type === 'checkbox' ? 'checked' : 'value';
    if (control[key] === value) continue;
    control[key] = value;
    control.dispatchEvent(new Event(control === search ? 'input' : 'change', {bubbles:true}));
  }
})();
