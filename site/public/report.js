// "Report a Rust effort": search GitHub, pick the Rust repository, confirm the original, send.
(() => {
  const me = document.currentScript;
  const API = me.dataset.api, INDEX = me.dataset.index, PR = me.dataset.pr;
  const triggers = [...document.querySelectorAll('[data-report]')];
  if (!triggers.length || !window.HTMLDialogElement) return;

  const norm = s => (s || '').toLowerCase().replace(/^gnu\s+/, '').replace(/[^a-z0-9]+/g, '');
  const h = (tag, attrs = {}, ...kids) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v; else if (k.startsWith('on')) el.addEventListener(k.slice(2), v); else el.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid);
    return el;
  };
  const rel = iso => {
    if (!iso) return '';
    const days = (Date.parse(iso) - Date.now()) / 864e5, f = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
    const a = Math.abs(days);
    return a < 1 ? 'today' : a < 30 ? f.format(Math.round(days), 'day') : a < 365 ? f.format(Math.round(days / 30.4), 'month') : f.format(Math.round(days / 365), 'year');
  };
  const compact = n => n >= 1e6 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0).replace(/\.0$/, '') + 'm' : n >= 1e3 ? (n / 1e3).toFixed(n < 1e4 ? 1 : 0).replace(/\.0$/, '') + 'k' : String(n);

  // ---------------------------------------------------------------- index
  const snapshot = ([stars, language, lastCommit, archived] = []) => ({ stars, language, lastCommit, archived: !!archived });
  const byStars = (a, b) => (b.stars ?? -1) - (a.stars ?? -1);
  const enrich = (saved, live) => live ? { ...saved, ...live, language: live.language || saved.language } : saved;
  let indexP = null, indexCache = null;
  const loadIndex = () => indexP || (indexP = fetch(INDEX).then(r => { if (!r.ok) throw 0; return r.json(); }).then(rows => {
    const byId = new Map(), byKey = new Map(), byCase = new Map(), aliases = new Map(), byRepo = new Map();
    for (const p of rows) {
      byId.set(p.i, p);
      if (p.g) byRepo.set(p.g, p);
      for (const [old, current] of Object.entries(p.aliases || {})) aliases.set(old, current);
      for (const k of [p.i, p.n, p.g && p.g.split('/')[1]]) { const n = norm(k); if (n.length > 1 && !byKey.has(n)) byKey.set(n, p); }
      for (const [c, ...meta] of p.c || []) {
        const k = c.toLowerCase().replace(/\/$/, ''), had = byCase.get(k);
        if (had) had.all.push(p); else byCase.set(k, { p, ...snapshot(meta), all: [p] });
      }
    }
    return (indexCache = { rows, byId, byKey, byCase, aliases, byRepo });
  }).catch(e => { indexP = null; throw e; }));

  // ---------------------------------------------------------------- GitHub search through the Worker
  // Turn repository links into an exact lookup. Never send URL parameters or fragments.
  function queryText(value) {
    const clean = value.trim();
    const m = clean.match(/^(?:(?:https?:\/\/)?(?:www\.)?github\.com\/)?([a-z0-9-]+\/[\w.-]+?)(?:\.git)?\/?(?:[?#].*)?$/i);
    if (m) return m[1];
    if (/:\/\/|^github\.com\//i.test(clean)) throw Error('Use a GitHub repository URL.');
    return clean;
  }
  const cache = new Map();
  async function ghSearch(q, rust) {
    const key = (rust ? 'r:' : 'a:') + q.toLowerCase().replace(/\s+/g, ' ');
    if (!cache.has(key)) {
      const p = fetch(`${API}/riir/search?${new URLSearchParams(rust ? { q, rust: 1 } : { q })}`).then(async r => {
        const body = await r.json().catch(() => ({}));
        if (!r.ok) { const e = new Error(r.status === 429 ? 'Too many searches. Wait a moment.' : r.status === 503 ? 'Search is busy. Try again shortly.' : 'Search failed.'); throw e; }
        return (body.items || []).slice(0, 8);
      });
      cache.set(key, p);
      p.catch(() => cache.delete(key));
    }
    return cache.get(key);
  }

  // A combobox: text input, debounced search, listbox navigable with arrows, Enter picks.
  let uid = 0;
  function combo({ label, placeholder, search, render, pick, delay = 300 }) {
    const id = 'rc' + (++uid);
    const input = h('input', { type: 'search', id: id + 'i', placeholder, autocomplete: 'off', spellcheck: 'false', role: 'combobox', 'aria-expanded': 'false', 'aria-controls': id + 'l', 'aria-autocomplete': 'list' });
    const list = h('ul', { class: 'r-list', id: id + 'l', role: 'listbox', 'aria-label': label });
    const note = h('p', { class: 'r-status', 'aria-live': 'polite' });
    let items = [], active = -1, timer = 0, last = null, seq = 0;
    const setActive = i => {
      active = i;
      [...list.children].forEach((li, n) => li.setAttribute('aria-selected', n === i ? 'true' : 'false'));
      if (i >= 0 && list.children[i]) { input.setAttribute('aria-activedescendant', list.children[i].id); list.children[i].scrollIntoView({ block: 'nearest' }); }
      else input.removeAttribute('aria-activedescendant');
    };
    const show = found => {
      items = found;
      list.replaceChildren(...found.map((it, n) => {
        const li = h('li', { role: 'option', id: `${id}o${n}`, 'aria-selected': 'false', onclick: () => pick(it), onmousemove: () => active !== n && setActive(n) }, render(it));
        return li;
      }));
      input.setAttribute('aria-expanded', found.length ? 'true' : 'false');
      setActive(found.length ? 0 : -1);
    };
    async function go(force) {
      let q;
      try { q = queryText(input.value); }
      catch (e) { last = null; show([]); note.textContent = e.message; return; }
      if (!force && q === last) return;          // duplicate or still in flight
      last = q;
      const mine = ++seq;
      if (!q) { show([]); note.textContent = ''; return; }
      list.setAttribute('aria-busy', 'true');
      try {
        const found = await search(q, partial => { if (mine === seq) show(partial); });
        if (mine !== seq) return;
        show(found);
        note.textContent = found.length ? '' : 'No matches';
      } catch (e) {
        if (mine !== seq) return;
        last = null;
        note.textContent = e && e.message ? e.message : 'Search failed.';
      } finally { if (mine === seq) list.removeAttribute('aria-busy'); }
    }
    input.addEventListener('input', () => {
      clearTimeout(timer); seq++; last = null; show([]); note.textContent = '';
      list.removeAttribute('aria-busy');
      timer = setTimeout(go, delay);
    });
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown' && items.length) { e.preventDefault(); setActive((active + 1) % items.length); }
      else if (e.key === 'ArrowUp' && items.length) { e.preventDefault(); setActive((active - 1 + items.length) % items.length); }
      else if (e.key === 'Enter') { e.preventDefault(); clearTimeout(timer); if (active >= 0 && items[active]) pick(items[active]); else go(true); }
    });
    const wrap = h('div', { class: 'r-combo' }, h('label', { class: 'screen', for: id + 'i' }, label), input, note, list);
    return { el: wrap, input, reset() { clearTimeout(timer); input.value = ''; last = null; seq++; list.removeAttribute('aria-busy'); show([]); note.textContent = ''; } };
  }

  const avatar = (src, size = 20) => h('img', { class: 'r-avatar', src: src ? src + (src.includes('?') ? '&' : '?') + 's=' + size * 2 : '/vendor/octicons/repo.svg', width: size, height: size, alt: '', loading: 'lazy' });
  function repoMeta(r) {
    const iso = r.pushed_at || r.lastCommit;
    const date = iso && iso.slice(0, 10);
    let updated;
    if (date && Number.isFinite(Date.parse(date))) {
      // Match the Rust GUI activity thresholds, measured in whole UTC days.
      const months = (Math.floor(Date.now() / 864e5) - Date.parse(date) / 864e5) / 30.44;
      const age = r.archived ? 'archived' : months <= 6 ? 'fresh' : months <= 24 ? 'slow' : 'stale';
      const title = (r.pushed_at ? 'Last push' : 'Last commit') + ' · ' + date;
      updated = h('time', { class: 'r-update ' + age, datetime: iso, title }, rel(iso));
    }
    return h('span', { class: 'r-meta' },
      h('span', { class: 'r-facts' },
        r.language ? h('span', { class: 'r-language', title: 'Primary language' }, r.language) : null,
        r.stars == null ? null : h('span', { title: r.stars + ' stars' }, '★ ' + compact(r.stars))),
      updated);
  }
  const repoRow = r => h('span', { class: 'r-repo' }, avatar(r.owner_avatar),
    h('span', { class: 'r-repo-text' },
      h('span', { class: 'r-name' }, r.full_name, r.archived ? h('span', { class: 'r-flag' }, 'archived') : null, r.listed ? h('span', { class: 'r-flag r-flag-listed' }, 'listed') : null),
      r.description ? h('span', { class: 'r-desc' }, r.description) : null),
    repoMeta(r));
  const projectRow = (p, chip, repo = snapshot(p.r)) => h('span', { class: 'r-repo' },
    p.m ? h('img', { class: 'r-avatar r-mark', src: `/icons/${encodeURIComponent(p.i)}.png`, width: 20, height: 20, alt: '' }) : h('span', { class: 'r-avatar r-blank' }),
    h('span', { class: 'r-repo-text' }, h('span', { class: 'r-name' }, p.n,
      chip ? null : h('span', { class: 'r-flag r-flag-listed' }, 'indexed'),
      repo.archived ? h('span', { class: 'r-flag' }, 'archived') : null), p.g ? h('span', { class: 'r-desc' }, p.g) : null),
    repoMeta(repo));

  // ---------------------------------------------------------------- guessing the original
  const PATTERNS = [
    /\b(?:re-?write|rewrite|port|re-?implementation|implementation|clone|version|translation)\s+of\s+(?:the\s+)?(?:gnu\s+)?([\w.+-]+(?:\s[\w.+-]+)?)/gi,
    /\b(?:alternative|replacement|successor)\s+(?:to|for)\s+(?:the\s+)?(?:gnu\s+)?([\w.+-]+(?:\s[\w.+-]+)?)/gi,
    /\b([\w.+-]+)\s+(?:re-?written\s+|rewrite\s+|clone\s+|port\s+|implementation\s+|implemented\s+)?(?:written\s+)?in\s+rust\b/gi,
    /\b([\w.+-]+)\s+(?:clone|replacement|compatible|alternative)\b/gi,
  ];
  const STOP = new Set(['a', 'an', 'the', 'this', 'it', 'written', 'and', 'or', 'is', 'fast', 'faster', 'simple', 'tool', 'tools', 'library', 'crate', 'rust', 'implementation', 'pure', 'safe', 'modern', 'small', 'blazingly', 'written', 'project', 'drop-in', 'dropin', 'binary', 'cli', 'command', 'program', 'version', 'fully', 'partially', 'compatible', 'that', 'which']);
  const plain = t => (t || '').replace(/```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]*`|^(?: {4}|\t|\$ ).*$/gm, ' ').replace(/!\[[^\]]*\]\([^)]*\)/g, ' ').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').replace(/<[^>]+>/g, ' ').replace(/[`*_#>]/g, ' ');
  function phrases(text) {
    const out = [];
    text = plain(text);
    for (const re of PATTERNS) for (const m of text.matchAll(re)) {
      const words = m[1].split(/\s+/);
      for (const w of [m[1], words[0], words[words.length - 1]]) {
        const x = w.replace(/^[.-]+|[.,:;-]+$/g, '');
        if (x && !STOP.has(x.toLowerCase()) && !out.includes(x)) out.push(x);
      }
    }
    return out;
  }
  const stripRs = name => name.toLowerCase().replace(/^(?:rust|rs)[-_]|[-_](?:rust|rs)$|^rust(?=[a-z]{3})|(?<=[a-z]{3})rs$/g, '');
  async function readme(full) {
    try {
      const r = await fetch(`https://raw.githubusercontent.com/${full}/HEAD/README.md`, {signal: AbortSignal.timeout(4000)});
      return r.ok ? (await r.text()).slice(0, 20000) : '';
    } catch { return ''; }
  }
  async function guessOriginal(rust, idx) {
    const own = norm(rust.full_name.split('/')[1]);
    const self = rust.full_name.toLowerCase();
    const fromText = t => { for (const x of phrases(t)) { const p = idx.byKey.get(norm(x)); if (p && p.g !== self && !(p.c || []).some(c => c[0] === self)) return { p }; } return null; };
    let g = fromText(rust.description);
    let named = phrases(rust.description)[0];
    if (!g) { const text = await readme(rust.full_name); g = fromText(text.slice(0, 4000)) || fromText(text); named = named || phrases(text)[0]; }
    if (!g) { const p = idx.byKey.get(norm(stripRs(rust.full_name.split('/')[1]))); if (p && norm(stripRs(rust.full_name.split('/')[1])) !== own) g = { p }; }
    if (g) return { project: g.p };
    // Not indexed: find the original on GitHub by the name the README gives.
    const want = named || stripRs(rust.full_name.split('/')[1]);
    if (!want || norm(want) === own) return null;
    try {
      const found = await ghSearch(want, false);
      const m = found.find(r => norm(r.full_name.split('/')[1]) === norm(want) && r.language !== 'Rust' && !r.fork);
      if (m) return { original: m };
    } catch {}
    return null;
  }

  // ---------------------------------------------------------------- the dialog
  const dlg = h('dialog', { class: 'report', 'aria-labelledby': 'report-title' });
  document.body.append(dlg);
  let state, fixed = null, prUrl = PR;
  const head = h('div', { class: 'r-head' }, h('h2', { id: 'report-title' }, 'Report a Rust effort'),
    h('button', { type: 'button', class: 'r-close', 'aria-label': 'Close', onclick: () => dlg.close() }, '×'));
  const body = h('div', { class: 'r-body' });
  const prLink = h('a', { class: 'pr-link', href: PR }, 'Pull request');
  dlg.append(head, body, h('div', { class: 'r-foot' }, prLink));
  dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener('keydown', e => {   // keep Tab inside the dialog
    if (e.key !== 'Tab') return;
    const f = [...dlg.querySelectorAll('a[href],button:not([disabled]),select:not([disabled]),input:not([type=hidden]):not([tabindex="-1"])')].filter(el => el.offsetParent !== null);
    if (!f.length) return;
    const first = f[0], lastEl = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); lastEl.focus(); }
    else if (!e.shiftKey && document.activeElement === lastEl) { e.preventDefault(); first.focus(); }
  });

  const rustCombo = combo({
    label: 'Rust repository', placeholder: 'Search or paste a GitHub URL',
    search: async (q, partial) => {
      // Match owner names locally too. Rank the combined relevant set before truncating.
      let local = [];
      try {
        const idx = await loadIndex();
        q = idx.aliases.get(q.toLowerCase()) || q;
        const lq = q.toLowerCase().trim();
        if (lq.length > 1) local = [...idx.byCase.entries()].filter(([k]) => /^[\w.-]+\/[\w.-]+$/.test(k) && (lq.includes('/') ? k === lq : k.includes(lq)))
          .map(([k, { all, p, ...meta }]) => ({ ...meta, full_name: k, html_url: 'https://github.com/' + k, owner_avatar: `https://avatars.githubusercontent.com/${k.split("/")[0]}`, listed: all }));
      } catch {}
      if (local.length) partial(local.sort(byStars).slice(0, 8));
      let remote = [];
      try { remote = await ghSearch(q, true); } catch (e) { if (!local.length) throw e; }
      const results = new Map(local.map(r => [r.full_name, r]));
      for (const r of remote) {
        const key = r.full_name.toLowerCase();
        const saved = results.get(key);
        const listed = indexCache?.byCase.get(key)?.all;
        results.set(key, { ...enrich(saved || {}, r), listed: listed || saved?.listed });
      }
      return [...results.values()].sort(byStars).slice(0, 8);
    },
    render: repoRow, pick: r => pickRust(r),
  });
  const origCombo = combo({
    label: 'Original project', placeholder: 'Search projects or paste a GitHub URL',
    search: async (q, partial) => {
      const idx = await loadIndex();
      q = idx.aliases.get(q.toLowerCase()) || q;
      const n = norm(q), lq = q.toLowerCase();
      const local = idx.rows.filter(p => lq.includes('/') ? p.g === lq : (n && norm(p.n).includes(n)) || p.i.includes(lq) || (p.g || '').includes(lq))
        .map(p => ({ kind: 'p', p, r: snapshot(p.r) }));
      const rank = items => items.sort((a, b) => byStars(a.r, b.r)).slice(0, 10);
      partial(rank(local));
      let remote = [];
      try { remote = await ghSearch(q, false); }
      catch (e) { if (!local.length) throw e; }
      const byRepo = new Map(local.filter(it => it.p.g).map(it => [it.p.g.toLowerCase(), it]));
      for (const r of remote) {
        const key = r.full_name.toLowerCase();
        const canonical = idx.aliases.get(key) || key;
        const match = byRepo.get(canonical);
        if (match) match.r = enrich(match.r, r);
        else {
          const p = idx.byRepo.get(canonical);
          const item = p ? { kind: 'p', p, r: enrich(snapshot(p.r), r) } : { kind: 'r', r };
          byRepo.set(canonical, item);
          local.push(item);
        }
      }
      return rank(local);
    },
    render: it => it.kind === 'p' ? projectRow(it.p, false, it.r) : repoRow(it.r),
    pick: it => { setOriginal(it.kind === 'p' ? { project: it.p } : { original: it.r }); },
  });

  const view = {
    find: h('section', { class: 'r-step' }, rustCombo.el),
    picked: h('div', { class: 'r-picked' }),
    listed: h('div', { class: 'r-listed', role: 'status' }),
    form: h('form', { class: 'r-form', novalidate: true }),
    done: h('div', { class: 'r-done', role: 'status', tabindex: '-1' }),
  };
  body.append(view.find, view.picked, view.listed, view.form, view.done);

  // form parts
  const chipRow = h('div', { class: 'r-field' });
  const relation = h('select', { id: 'r-relation', onchange: () => {
    state.status = relation.value;
    if (state.status === 'native') { state.editing = false; origCombo.reset(); }
    sync();
  }}, ...[['auto','Automatic'],['alternative','Alternative'],['underway','Partial rewrite'],
          ['implementation','Reimplementation'],['native','Rust-native project']].map(([value, text]) => h('option', {value}, text)));
  const originalLabel = h('div', { class: 'r-label' }, 'Original project');
  const hint = h('p', { class: 'r-hint' });
  const duplicate = h('div', { class: 'r-duplicate', role: 'status' });
  const note = h('input', { type: 'text', id: 'r-note', maxlength: '400', placeholder: 'Note (optional)', autocomplete: 'off' });
  const user = h('input', { type: 'text', id: 'r-user', maxlength: '40', placeholder: 'GitHub username (optional)', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false' });
  const trap = h('input', { type: 'text', name: 'website', tabindex: '-1', autocomplete: 'off', class: 'r-hp', 'aria-hidden': 'true' });
  const send = h('button', { type: 'submit', class: 'cta r-send' }, 'Create public issue');
  const err = h('p', { class: 'r-error', role: 'alert' });
  view.form.append(
    h('label', { class: 'r-label', for: 'r-relation' }, 'Relationship'), relation, hint,
    originalLabel, chipRow, duplicate,
    h('label', { class: 'screen', for: 'r-note' }, 'Note'), note,
    h('label', { class: 'screen', for: 'r-user' }, 'GitHub username'), h('div', { class: 'r-at' }, h('span', { 'aria-hidden': 'true' }, '@'), user),
    trap, err, send);
  view.form.addEventListener('submit', e => { e.preventDefault(); submit(); });

  function show(...names) { for (const [k, el] of Object.entries(view)) el.hidden = !names.includes(k); }

  function reset() {
    state = { rust: null, project: fixed, original: null, status: 'auto', guessing: false, editing: false };
    send.textContent = 'Create public issue'; rustCombo.reset(); origCombo.reset(); note.value = ''; user.value = ''; trap.value = ''; err.textContent = '';
    show('find'); sync();
  }

  function open(trigger) {
    fixed = trigger.dataset.project || null;
    prLink.href = trigger.dataset.pr || PR;
    reset();
    loadIndex().catch(() => {});
    dlg.showModal();
    rustCombo.input.focus();
  }

  async function pickRust(r) {
    state.rust = r; state.original = null; state.project = fixed; state.status = 'auto'; state.editing = false;
    origCombo.reset(); note.value = ''; err.textContent = ''; state.guessing = false; state.another = false;
    relation.querySelector('[value=native]').hidden = !!fixed;
    relation.querySelector('[value=native]').disabled = !!fixed;
    view.picked.replaceChildren(repoRow(r), h('button', { type: 'button', class: 'r-change', onclick: () => { state.rust = null; show('find'); rustCombo.input.focus(); rustCombo.input.select(); } }, 'Change'));
    let idx;
    try { idx = await loadIndex(); } catch { idx = { byCase: new Map(), byKey: new Map(), byId: new Map(), rows: [] }; }
    if (state.rust !== r) return;
    const key = r.full_name.toLowerCase();
    let listed = r.listed || (idx.byCase.get(key) || idx.byCase.get('https://github.com/' + key) || {}).all;
    if (listed && fixed) listed = listed.some(p => p.i === fixed) ? listed.filter(p => p.i === fixed) : null;   // on a project page, only that project counts
    if (listed) {
      const own = norm(r.full_name.split('/')[1]);
      listed = [...listed].sort((a, b) => (norm(b.i) === own) - (norm(a.i) === own)).slice(0, 4);
      view.listed.replaceChildren(h('strong', {}, 'Already listed'), ...listed.map(p => h('a', { href: `/projects/${encodeURIComponent(p.i)}/` }, p.n)));
      if (!fixed) view.listed.append(h('button', {type:'button', class:'r-change', onclick: () => {
        show('picked','form'); state.another = true; state.editing = true; sync(); relation.focus();
      }}, 'Add another relationship'));
      show('picked', 'listed');
      view.listed.querySelector('a').focus();
      return;
    }
    begin(r, idx);
  }
  async function begin(r, idx) {
    show('picked', 'form');
    if (!fixed) {
      state.guessing = true; sync();
      const g = await guessOriginal(r, idx).catch(() => null);
      if (state.rust !== r) return;
      state.guessing = false;
      if (!state.editing && state.status !== 'native' && g) setOriginal(g, true); else sync();
    } else sync();
    relation.focus();
  }

  function setOriginal(g, quiet) {
    state.project = g.project ? g.project.i : null;
    state.original = g.original || null;
    state.editing = false;
    origCombo.reset();
    sync();
    if (!quiet) relation.focus();
  }

  function chip() {
    if (state.guessing) return h('span', { class: 'r-chip', 'aria-busy': 'true' }, h('span', { class: 'r-dots', 'aria-label': 'Finding the original' }));
    let content = null;
    const idxP = state.project && indexCache && indexCache.byId.get(state.project);
    if (idxP) content = projectRow(idxP, true);
    else if (state.original) content = repoRow(state.original);
    if (!content) return null;
    return h('span', { class: 'r-chip' }, content,
      h('button', { type: 'button', class: 'r-change', onclick: () => { state.editing = true; sync(); origCombo.input.focus(); } }, 'Change'));
  }

  function sync() {
    if (!state) return;
    const c = (state.editing || (!state.guessing && !state.project && !state.original)) ? null : chip();
    if (c || chipRow.firstChild !== origCombo.el) chipRow.replaceChildren(c || origCombo.el);
    const native = state.status === 'native';
    relation.value = state.status;
    originalLabel.hidden = chipRow.hidden = native;
    originalLabel.textContent = state.status === 'auto' && !fixed && !state.another ? 'Original project (optional)' : 'Original project';
    hint.textContent = ({
      auto:'Choose an original below if known.',
      alternative:'Same task, different interface.',
      underway:'Targets the original with compatibility gaps.',
      implementation:'Implements a specific interface, protocol or format.',
      native:'The project itself is written in Rust.'
    })[state.status];
    const chosen = !state.editing && (state.project || state.original);
    const key = state.rust?.full_name.toLowerCase();
    const existing = key && indexCache?.byCase.get(key)?.all;
    const origKey = state.original?.full_name.toLowerCase();
    const already = existing?.find(p => native ? p.g === key : chosen && (p.i === state.project || (origKey && p.g === origKey)));
    const self = key && !native && chosen && (indexCache?.byId.get(state.project)?.g || state.original?.full_name.toLowerCase()) === key;
    duplicate.replaceChildren();
    if (already) duplicate.append('Already listed under ', h('a', {href:'/projects/'+encodeURIComponent(already.i)+'/'}, already.n));
    else if (self) duplicate.textContent = 'Choose a different original project.';
    const unresolved = !native && !chosen && (state.another || state.status !== 'auto' || origCombo.input.value.trim());
    send.disabled = !state.rust || already || self || unresolved || state.sending || (state.guessing && !native);
    relation.disabled = !!state.sending;
    for (const btn of dlg.querySelectorAll('.r-change')) btn.disabled = !!state.sending;
    note.disabled = user.disabled = !!state.sending;
  }

  origCombo.input.addEventListener('input', sync);
  async function submit() {
    if (send.disabled) return;
    err.textContent = '';
    const submitting = state;
    const native = state.status === 'native';
    const o = native || state.editing ? null : state.original;
    const payload = {
      v: 1, rust: { full_name: state.rust.full_name }, project: native || state.editing ? null : state.project || null,
      original: state.project ? null : o ? { full_name: o.full_name, url: o.html_url, name: o.full_name.split('/')[1] } : null,
      status: state.status, note: note.value.trim(), contributor: user.value.trim().replace(/^@/, ''), website: trap.value,
    };
    state.sending = true; send.textContent = 'Sending'; sync();
    let r, data = {};
    try {
      r = await fetch(`${API}/riir/effort`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload) });
      data = await r.json().catch(() => ({}));
    } catch { r = null; }
    if (state !== submitting) return;
    state.sending = false; send.textContent = 'Create public issue'; sync();
    if (r && (r.status === 201 || r.status === 202)) {
      view.done.replaceChildren(
        h('strong', {}, r.status === 201 ? 'Sent' : 'Queued'),
        r.status === 201 && data.url ? h('a', { href: data.url }, `Issue #${data.number}`) : null,
        h('button', { type: 'button', class: 'cta-quiet', onclick: () => { reset(); rustCombo.input.focus(); } }, 'Report another'));
      show('picked', 'done');
      view.done.focus();
      return;
    }
    const e = data.error;
    err.textContent = !r ? 'Could not reach the server.'
      : e === 'not rust' ? 'This repository is not a Rust project.'
      : e === 'archived' ? 'This repository is archived.'
      : e === 'not found' ? 'Repository not found.'
      : r.status === 429 ? 'Too many reports. Try again later.'
      : r.status === 503 ? 'GitHub is busy. Try again shortly.'
      : 'Could not send.';
  }

  for (const t of triggers) t.addEventListener('click', e => { e.preventDefault(); open(t); loadIndex().then(sync).catch(() => {}); });
  if (location.hash === '#report') { const t = triggers.find(t => !t.dataset.project) || triggers[0]; open(t); loadIndex().then(sync).catch(() => {}); }
})();
