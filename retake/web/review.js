/* Retake review page: the person pauses, marks a point or draws on the frame, writes, and the note lands as JSON
   next to the video (see retake/store.py). No build step, no dependencies. */
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const CFG = window.RETAKE || { base: '', title: 'Retake', owner: false };

  // ---------------------------------------------------------------- words (English + Portuguese)
  const WORDS = {
    en: {
      back: 'All videos', help: 'How it works', close: 'Close', videos: 'videos', lead: 'Pick a video, pause where something should change, mark the spot and write. Your notes reach the editor right away.',
      emptyListQ: 'No videos here yet.', emptyListA: 'They show up here as soon as they are added to the project.',
      emptyOwnerQ: 'Put the videos in this folder:', emptyOwnerA: (f, v, base) => `They show up here by themselves. ${f} becomes version ${v} of “${base}”.`, loadFailed: 'Could not open this project. The link may be off. Trying again…',
      preparing: 'Preparing a light copy of this video. It will play in a moment.',
      tPin: 'Point', tPen: 'Pen', tArrow: 'Arrow', tBox: 'Box', tCircle: 'Circle', cRed: 'Red', cYellow: 'Yellow', cBlue: 'Blue', undo: 'Undo last drawing (⌘Z)',
      playPause: 'Play / pause (space)', back1s: 'Back 1 second (shift ←)', back1f: 'Back 1 frame (←)', fwd1f: 'Forward 1 frame (→)', fwd1s: 'Forward 1 second (shift →)', speed: 'Speed', loop: 'Repeat the marked range (\\)',
      tlHint: 'Tap or drag to move · dots are notes', notePh: 'What should change here? E.g. the caption covers the face; the cut comes too early.',
      rangeStart: 'Range start', rangeEnd: 'Range end', add: 'Add note', at: 'at', notes: 'Notes', fPending: 'To do', fFixed: 'Fixed', fAll: 'All',
      nameQ: 'What is your name?', nameWhy: 'It shows on your notes, so the editor knows who asked.', namePh: 'Your name', continue: 'Continue',
      helpTitle: 'How it works', frame: 'frame', range: 'range', drawing: 'drawing', drawings: 'drawings', point: 'point', remove: 'Remove',
      s_open: 'Open', s_fixed: 'Fixed, check it', s_approved: 'Approved', s_still_there: 'Still there',
      approve: 'Approve', stillThere: 'Still there', markFixed: 'Mark fixed', reopen: 'Reopen', reply: 'Reply', send: 'Send', replyPh: 'Write a reply',
      checkFixes: (n) => `Check ${n} fix${n === 1 ? '' : 'es'}`, checking: (i, n) => `Checking fix ${i} of ${n}`, playHere: 'Play here', skip: 'Skip', stop: 'Stop', compareAB: 'Before ⇄ now',
      pendingOf: (p, n) => `${p} to do of ${n}`, noNotes: 'No notes yet. Pause where something should change, tap the video to mark the spot, write and add.', noneHere: 'No notes in this filter.',
      writeFirst: 'Write the note first', saved: 'Saved. The editor already has it.', notSaved: 'Not saved: the link stopped working. Tell the person who sent it.', imageFailed: 'Note saved, but not the picture of the frame',
      updated: 'Notes updated', newVersion: (v) => `Version ${v} arrived`, open: 'Open', allChecked: 'Done, all checked', startFirst: 'Mark the start first', markRange: 'Mark start and end to repeat',
      compare: (v) => `Compare with v${v}`, comparing: (v) => `Comparing with v${v}`, now: 'now', before: 'before', latest: 'latest', fixedIn: (v) => `fixed in v${v}`, onV: (v) => `on v${v}`,
      deleteQ: 'Tap again to delete', tooFast: 'Too many notes in a short time. Wait a minute and try again.', mutedOn: 'Sound off', mutedOff: 'Sound on', speedTo: (s) => `Speed ${s}×`, you: 'you', version: 'Version',
      steps: ['Pick a video. The newest version opens first.', 'Pause where something should change. Tap the video to mark the spot, or draw with the pen, arrow, box or circle.', 'If the problem lasts a while, mark the start and the end of the range.', 'Write what should change and tap <b>Add note</b>. It is saved right away, with a picture of the frame.', 'When the editor fixes something, the note turns <b>Fixed</b>. Tap <b>Check fixes</b> to see each one, and approve it or say it is still there. Use <b>Compare</b> and drag the white line to see before and after.'],
      keys: [['space / K', 'play / pause'], ['← →', 'one frame back / forward'], ['shift + ← →', 'one second'], ['[ ]', 'slower / faster'], [', .', 'previous / next note'], ['I O', 'range start / end · \\ repeat it'], ['N', 'write a note at this frame'], ['V P A R E', 'point, pen, arrow, box, circle'], ['⌘ Z', 'undo the last drawing'], ['Esc', 'drop the point, drawing and range'], ['B', 'comparing: show only before / now'], ['Y', 'checking fixes: approve and go to the next'], ['M · F', 'sound · full screen'], ['?', 'this help']],
      ago: { now: 'just now', m: 'min ago', h: 'h ago', d: 'd ago' },
    },
    pt: {
      back: 'Todos os vídeos', help: 'Como funciona', close: 'Fechar', videos: 'vídeos', lead: 'Escolha um vídeo, pause onde algo deve mudar, marque o lugar e escreva. Suas notas chegam na hora para quem edita.',
      emptyListQ: 'Ainda não há vídeos aqui.', emptyListA: 'Eles aparecem aqui assim que entram no projeto.',
      emptyOwnerQ: 'Coloque os vídeos nesta pasta:', emptyOwnerA: (f, v, base) => `Eles aparecem aqui sozinhos. ${f} vira a versão ${v} de “${base}”.`, loadFailed: 'Não consegui abrir este projeto. O link pode estar desligado. Tentando de novo…',
      preparing: 'Preparando uma cópia leve deste vídeo. Já já ele toca.',
      tPin: 'Ponto', tPen: 'Caneta', tArrow: 'Seta', tBox: 'Caixa', tCircle: 'Círculo', cRed: 'Vermelho', cYellow: 'Amarelo', cBlue: 'Azul', undo: 'Desfazer o último desenho (⌘Z)',
      playPause: 'Tocar / pausar (espaço)', back1s: 'Voltar 1 segundo (shift ←)', back1f: 'Voltar 1 quadro (←)', fwd1f: 'Avançar 1 quadro (→)', fwd1s: 'Avançar 1 segundo (shift →)', speed: 'Velocidade', loop: 'Repetir o trecho marcado (\\)',
      tlHint: 'Toque ou arraste para ir · bolinhas são notas', notePh: 'O que mudar aqui? Ex.: a legenda cobre o rosto; o corte vem cedo demais.',
      rangeStart: 'Início do trecho', rangeEnd: 'Fim do trecho', add: 'Adicionar nota', at: 'em', notes: 'Notas', fPending: 'A fazer', fFixed: 'Corrigidas', fAll: 'Todas',
      nameQ: 'Qual é o seu nome?', nameWhy: 'Ele aparece nas suas notas, para quem edita saber quem pediu.', namePh: 'Seu nome', continue: 'Continuar',
      helpTitle: 'Como funciona', frame: 'quadro', range: 'trecho', drawing: 'desenho', drawings: 'desenhos', point: 'ponto', remove: 'Tirar',
      s_open: 'Aberta', s_fixed: 'Corrigida, confira', s_approved: 'Aprovada', s_still_there: 'Ainda está lá',
      approve: 'Aprovar', stillThere: 'Ainda está lá', markFixed: 'Marcar corrigida', reopen: 'Reabrir', reply: 'Responder', send: 'Enviar', replyPh: 'Escreva uma resposta',
      checkFixes: (n) => `Conferir ${n} correç${n === 1 ? 'ão' : 'ões'}`, checking: (i, n) => `Conferindo correção ${i} de ${n}`, playHere: 'Tocar aqui', skip: 'Pular', stop: 'Sair', compareAB: 'Antes ⇄ agora',
      pendingOf: (p, n) => `${p} a fazer de ${n}`, noNotes: 'Nenhuma nota ainda. Pause onde algo deve mudar, toque no vídeo para marcar o lugar, escreva e adicione.', noneHere: 'Nenhuma nota neste filtro.',
      writeFirst: 'Escreva a nota primeiro', saved: 'Salvo. Quem edita já recebeu.', notSaved: 'Não salvou: o link parou de funcionar. Avise quem mandou.', imageFailed: 'A nota foi salva, mas a foto do quadro não',
      updated: 'Notas atualizadas', newVersion: (v) => `Chegou a versão ${v}`, open: 'Abrir', allChecked: 'Pronto, todas conferidas', startFirst: 'Marque o início antes do fim', markRange: 'Marque início e fim para repetir',
      compare: (v) => `Comparar com v${v}`, comparing: (v) => `Comparando com v${v}`, now: 'agora', before: 'antes', latest: 'mais nova', fixedIn: (v) => `corrigida na v${v}`, onV: (v) => `na v${v}`,
      deleteQ: 'Toque de novo para apagar', tooFast: 'Muitas notas em pouco tempo. Espere um minuto e tente de novo.', mutedOn: 'Sem som', mutedOff: 'Com som', speedTo: (s) => `Velocidade ${s}×`, you: 'você', version: 'Versão',
      steps: ['Escolha um vídeo. A versão mais nova abre primeiro.', 'Pause onde algo deve mudar. Toque no vídeo para marcar o lugar, ou desenhe com caneta, seta, caixa ou círculo.', 'Se o problema dura um tempo, marque o início e o fim do trecho.', 'Escreva o que mudar e toque em <b>Adicionar nota</b>. Fica salvo na hora, com a foto do quadro.', 'Quando quem edita corrigir, a nota vira <b>Corrigida</b>. Toque em <b>Conferir correções</b> para ver cada uma e aprovar ou dizer que ainda está lá. Use <b>Comparar</b> e arraste a linha branca para ver antes e depois.'],
      keys: [['espaço / K', 'tocar / pausar'], ['← →', 'um quadro para trás / para frente'], ['shift + ← →', 'um segundo'], ['[ ]', 'mais devagar / mais rápido'], [', .', 'nota anterior / próxima'], ['I O', 'início / fim do trecho · \\ repetir'], ['N', 'escrever nota neste quadro'], ['V P A R E', 'ponto, caneta, seta, caixa, círculo'], ['⌘ Z', 'desfazer o último desenho'], ['Esc', 'descartar ponto, desenho e trecho'], ['B', 'comparando: só antes / agora'], ['Y', 'conferindo: aprovar e ir para a próxima'], ['M · F', 'som · tela cheia'], ['?', 'esta ajuda']],
      ago: { now: 'agora', m: 'min atrás', h: 'h atrás', d: 'd atrás' },
    },
  };
  const qlang = new URLSearchParams(location.search).get('lang');
  const LANG = qlang && WORDS[qlang] ? qlang : ((navigator.language || 'en').toLowerCase().startsWith('pt') ? 'pt' : 'en');
  const W = WORDS[LANG];
  document.documentElement.lang = LANG === 'pt' ? 'pt-BR' : 'en';
  document.querySelectorAll('[data-i18n]').forEach((el) => (el.textContent = W[el.dataset.i18n]));
  document.querySelectorAll('[data-i18n-title]').forEach((el) => { el.title = W[el.dataset.i18nTitle]; el.setAttribute('aria-label', W[el.dataset.i18nTitle]); });
  document.querySelectorAll('[data-i18n-label]').forEach((el) => el.setAttribute('aria-label', W[el.dataset.i18nLabel]));
  document.querySelectorAll('[data-i18n-ph]').forEach((el) => (el.placeholder = W[el.dataset.i18nPh]));

  // ---------------------------------------------------------------- state
  const v = $('v'), v2 = $('v2'), stage = $('stage'), ov = $('ov'), tl = $('tl'), txt = $('txt');
  let project = null, video = null, ver = null, cmpVer = null;
  let notes = [], notesMtime = 0;
  let author = '';
  try { author = localStorage.getItem('retake-author') || ''; } catch {}
  // a random id kept by this browser: only the browser that wrote a note can delete it (the server keeps a hash)
  let browserId = '';
  try { browserId = localStorage.getItem('retake-browser') || ''; } catch {}
  if (!/^[A-Za-z0-9_-]{16,64}$/.test(browserId)) {
    const b = new Uint8Array(16); crypto.getRandomValues(b);
    browserId = btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    try { localStorage.setItem('retake-browser', browserId); } catch {}
  }
  let browserHash = '';
  (async () => {
    try {
      const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('retake:' + browserId));
      browserHash = [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, '0')).join('').slice(0, 32);
      if (video) render();
    } catch {}
  })();
  let tool = 'pin', color = '#FF4D3A';
  let draft = { pin: null, shapes: [] }, live = null;
  let range = { a: null, b: null }, loopOn = false, selected = null;
  let cmp = { x: 0.5, solo: false };
  let tour = null, filter = 'pend', wave = null;
  const STCOL = () => { const s = getComputedStyle(document.documentElement); return { open: s.getPropertyValue('--accent').trim() || '#2F6BFF', fixed: '#1D1D1F', approved: '#34C759', still_there: '#FF3B30' }; };

  const fps = () => (ver && ver.fps) || 30;
  const pad = (x, n = 2) => String(x).padStart(n, '0');
  const fmt = (t) => { t = Math.max(0, t || 0); const m = Math.floor(t / 60), s = t - m * 60; return `${pad(m)}:${pad(s.toFixed(2), 5)}`; };
  const frameOf = (t) => Math.round((t || 0) * fps());
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ago = (iso) => {
    const d = (Date.now() - new Date(iso).getTime()) / 1000; if (!isFinite(d)) return '';
    if (d < 60) return W.ago.now; if (d < 3600) return `${Math.floor(d / 60)} ${W.ago.m}`; if (d < 86400) return `${Math.floor(d / 3600)} ${W.ago.h}`; return `${Math.floor(d / 86400)} ${W.ago.d}`;
  };
  const X_ICON = '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  let toastT = null;
  function toast(msg, opts = {}) {
    const el = $('toast'); el.className = 'toast' + (opts.warn ? ' warn' : ''); el.innerHTML = ''; el.append(document.createTextNode(msg));
    if (opts.action) { const b = document.createElement('button'); b.textContent = opts.action[0]; b.onclick = () => { el.hidden = true; opts.action[1](); }; el.append(b); }
    el.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => (el.hidden = true), opts.ms || 2600);
  }

  // ---------------------------------------------------------------- server
  async function api(path, body) {
    const r = await fetch(CFG.base + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' });
    const j = await r.json().catch(() => ({}));
    if (r.status === 429) throw new Error(W.tooFast);
    if (!r.ok) throw new Error(j.error || r.status);
    return j;
  }
  const mediaUrl = (vid, n) => `${CFG.base}/media/${vid}/${n}`;
  const thumbUrl = (vid, n) => `${CFG.base}/thumb/${vid}/${n}`;

  async function loadProject() {
    project = await api('/api/project');
    $('eyebrow').innerHTML = '<b>Retake</b>';
    document.title = `${project.title} · Retake`;
    return project;
  }

  // ---------------------------------------------------------------- name
  // the sheets are modal <dialog>s: the browser keeps the focus inside, closes on Esc and gives the focus back
  document.querySelectorAll('dialog').forEach((d) => (d.onclick = (e) => { if (e.target === d) d.close(); }));
  function askName(then) {
    $('nameIn').value = author; $('nameSheet').showModal();
    $('nameForm').onsubmit = (e) => {
      e.preventDefault(); const n = $('nameIn').value.trim(); if (!n) return;
      author = n; try { localStorage.setItem('retake-author', n); } catch {}
      $('nameSheet').close(); showWho(); if (then) then();
    };
  }
  function showWho() { const b = $('whoBtn'); b.hidden = !author; b.textContent = author; b.title = W.nameQ; }
  $('whoBtn').onclick = () => askName();

  // ---------------------------------------------------------------- routing (#/<video>/<version>)
  function route() {
    const m = location.hash.match(/^#\/([a-z0-9-]+)(?:\/v(\d+))?/);
    if (m && project) {
      const vid = project.videos.find((x) => x.id === m[1]);
      if (vid) return openVideo(vid, m[2] ? +m[2] : null);
    }
    showList();
  }
  window.addEventListener('hashchange', route);
  $('back').onclick = () => { location.hash = ''; };

  // ---------------------------------------------------------------- list of videos
  function showList() {
    video = null; ver = null; tour = null; v.pause(); v.removeAttribute('src'); v.load();
    $('listView').hidden = false; $('reviewView').hidden = true; $('back').hidden = true; $('vers').hidden = true;
    $('h1').textContent = project ? project.title : CFG.title;
    document.title = `${project ? project.title : CFG.title} · Retake`;
    renderList();
  }
  function renderList() {
    if (!project) return;
    const g = $('grid'); g.innerHTML = '';
    const empty = !project.videos.length;
    $('lead').textContent = W.lead; $('lead').hidden = empty;
    $('listEmpty').hidden = !empty;
    // only the owner's page knows the folder (see project_get in server.py)
    $('emptyQ').textContent = CFG.folder ? W.emptyOwnerQ : W.emptyListQ;
    $('emptyFolder').hidden = !CFG.folder; $('emptyFolder').textContent = CFG.folder || '';
    $('emptyA').textContent = CFG.folder ? W.emptyOwnerA(...CFG.example) : W.emptyListA;
    for (const x of project.videos) {
      const last = x.versions[x.versions.length - 1], s = x.notes;
      const b = document.createElement('button'); b.className = 'vcard';
      b.innerHTML = `<div class="thumb"><span class="badge">v${esc(last.v)}</span></div>
        <div class="body"><div class="title"></div><div class="meta"><span>${esc(ago(last.added))}</span>${s.pending ? `<span><i class="dot open"></i> ${esc(s.pending)} ${esc(W.fPending.toLowerCase())}</span>` : ''}${s.fixed ? `<span><i class="dot fixed"></i> ${esc(s.fixed)} ${esc(W.fFixed.toLowerCase())}</span>` : ''}</div></div>`;
      b.querySelector('.thumb').style.backgroundImage = `url("${encodeURI(thumbUrl(x.id, last.v))}")`;
      b.querySelector('.title').textContent = x.title;
      b.onclick = () => { location.hash = `#/${x.id}`; };
      g.append(b);
    }
  }

  // ---------------------------------------------------------------- one video
  function openVideo(x, n) {
    const changed = !video || video.id !== x.id;
    video = x;
    const target = x.versions.find((y) => y.v === n) || x.versions[x.versions.length - 1];
    $('listView').hidden = true; $('reviewView').hidden = false; $('back').hidden = false; $('vers').hidden = false;
    $('h1').textContent = x.title; $('eyebrow').textContent = project.title;
    document.title = `${x.title} · Retake`;
    if (changed) { notes = []; notesMtime = 0; selected = null; tour = null; cmpVer = null; clearDraft(); }
    setVersion(target.v, !changed);
    if (changed) loadNotes(true);
  }
  function renderVers() {
    const el = $('vers'); el.innerHTML = '';
    if (video.versions.length > 1) {
      const tabs = document.createElement('div'); tabs.className = 'tabs'; tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', W.version);
      for (const y of video.versions) {
        const b = document.createElement('button'); b.textContent = `v${y.v}`; b.className = y.v === ver.v ? 'on' : ''; b.setAttribute('aria-pressed', y.v === ver.v);
        b.title = `${W.version} ${y.v}${y.v === video.latest ? ' · ' + W.latest : ''}`;
        b.onclick = () => { location.hash = `#/${video.id}/v${y.v}`; };
        tabs.append(b);
      }
      el.append(tabs);
      const prev = cmpVer || [...video.versions].reverse().find((y) => y.v < ver.v)?.v || video.versions.find((y) => y.v !== ver.v)?.v;
      const c = document.createElement('button'); c.className = 'cmp' + (cmpVer ? ' on' : '');
      c.innerHTML = '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 3v18"/></svg><span></span>';
      c.querySelector('span').textContent = cmpVer ? W.comparing(cmpVer) : W.compare(prev);
      c.onclick = () => setCompare(cmpVer ? null : prev);
      el.append(c);
    }
  }
  function setVersion(n, keepTime) {
    const t = keepTime ? v.currentTime : 0;
    ver = video.versions.find((y) => y.v === n) || video.versions[video.versions.length - 1];
    if (cmpVer === ver.v) cmpVer = null;
    setAspect(ver.width, ver.height);
    $('wait').hidden = ver.ready !== false;
    v.src = mediaUrl(video.id, ver.v);
    if (t) v.addEventListener('loadedmetadata', () => { v.currentTime = Math.min(t, v.duration || t); }, { once: true });
    renderVers(); layoutCmp(); if (cmpVer) setCompare(cmpVer);
    loadWave(mediaUrl(video.id, ver.v));
    render();
  }

  function setAspect(w, h) {
    if (!w || !h) { w = 16; h = 9; }
    stage.style.setProperty('--ar', `${w} / ${h}`); stage.style.setProperty('--arn', (w / h).toFixed(4));
    requestAnimationFrame(() => { drawOv(); drawTL(); });
  }

  // ---------------------------------------------------------------- notes: load, poll, save
  async function loadNotes(force) {
    if (!video) return;
    try {
      const r = await api(`/api/notes/${video.id}`);
      if (force || Math.abs((r.mtime || 0) - notesMtime) > 0.0005) {
        const first = !notesMtime && !force;
        notes = r.notes || []; notesMtime = r.mtime || 0; render();
        if (!force && !first) toast(W.updated);
      }
    } catch {}
  }
  setInterval(() => { if (!document.hidden && video) loadNotes(false); }, 3000);
  // new versions or videos: check every 15 s
  setInterval(async () => {
    if (document.hidden || !project) return;
    try {
      const old = project; const p = await api('/api/project'); project = p;
      if (video) {
        const nv = p.videos.find((x) => x.id === video.id);
        if (nv) {
          const oldLatest = video.latest; video = nv; ver = nv.versions.find((y) => y.v === ver.v) || ver;
          if (nv.latest > oldLatest) toast(W.newVersion(nv.latest), { action: [W.open, () => { location.hash = `#/${nv.id}/v${nv.latest}`; }], ms: 10000 });
          if (ver.ready !== false && !$('wait').hidden) { $('wait').hidden = true; v.src = mediaUrl(video.id, ver.v); }
          renderVers();
        }
      } else if (JSON.stringify(old.videos) !== JSON.stringify(p.videos)) renderList();
    } catch {}
  }, 15000);

  async function post(path, body) {
    try { const r = await api(path, body); if (r.mtime) notesMtime = r.mtime; return r; }
    catch (e) { toast(String(e.message || '').length > 3 && !/^\d+$/.test(e.message) ? e.message : W.notSaved, { warn: true, ms: 5000 }); throw e; }
  }
  async function act(n, body) {
    const r = await post(`/api/notes/${video.id}/${n.id}`, { author, browser: browserId, ...body });
    if (r.note) Object.assign(n, r.note); else notes = notes.filter((x) => x.id !== n.id);
    render();
  }

  // ---------------------------------------------------------------- compare (before / after)
  function setCompare(n) {
    cmpVer = n && n !== ver.v ? n : null;
    if (cmpVer) {
      v2.src = mediaUrl(video.id, cmpVer); v2.hidden = false; cmp.solo = false; cmp.x = 0.5;
      v2.addEventListener('loadedmetadata', () => syncCmp(true), { once: true });
    } else { v2.hidden = true; v2.removeAttribute('src'); }
    layoutCmp(); renderVers(); renderTour();
  }
  function layoutCmp() {
    const on = !!cmpVer;
    $('wipe').hidden = !on || cmp.solo; $('tagL').hidden = !on || cmp.solo; $('tagR').hidden = !on;
    if (!on) return;
    const newer = ver.v > cmpVer;     // the newer version is "now", whichever side it is on
    $('tagL').textContent = `${newer ? W.now : W.before} · v${ver.v}`;
    $('tagR').textContent = `${newer ? W.before : W.now} · v${cmpVer}`;
    if (cmp.solo) v2.style.clipPath = 'none';
    else { v2.style.clipPath = `inset(0 0 0 ${cmp.x * 100}%)`; $('wipe').style.left = cmp.x * 100 + '%'; }
  }
  const syncCmp = (force) => { if (!cmpVer || !v2.duration) return; if (force || Math.abs(v2.currentTime - v.currentTime) > 0.08) v2.currentTime = Math.min(v.currentTime, v2.duration); };
  v.addEventListener('play', () => { if (cmpVer) { syncCmp(true); v2.playbackRate = v.playbackRate; v2.play().catch(() => {}); } });
  v.addEventListener('pause', () => { if (cmpVer) { v2.pause(); syncCmp(true); } });
  v.addEventListener('seeked', () => syncCmp(true));
  {
    let drag = false; const w = $('wipe');
    w.addEventListener('pointerdown', (e) => { drag = true; w.setPointerCapture(e.pointerId); e.stopPropagation(); });
    w.addEventListener('pointermove', (e) => { if (!drag) return; const r = stage.getBoundingClientRect(); cmp.x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)); layoutCmp(); });
    w.addEventListener('pointerup', () => (drag = false)); w.addEventListener('pointercancel', () => (drag = false));
  }
  const toggleAB = () => { if (!cmpVer) return; cmp.solo = !cmp.solo; layoutCmp(); };

  // ---------------------------------------------------------------- player
  function tick() {
    const t = v.currentTime;
    if (loopOn && range.a != null && range.b != null && !v.paused && t >= range.b) v.currentTime = range.a;
    $('tc').innerHTML = `${fmt(t)} <span>· ${W.frame} ${frameOf(t)}</span>`;
    $('addAt').textContent = `${W.at} ${fmt(range.a ?? t)}`;
    $('icPlay').hidden = !v.paused; $('icPause').hidden = v.paused;
    if (!v.paused) syncCmp(false);
    drawOv(); drawTL(); markCurrent();
    if (!v.paused) requestAnimationFrame(tick);
  }
  ['play', 'pause', 'seeked', 'loadedmetadata', 'timeupdate'].forEach((ev) => v.addEventListener(ev, tick));
  v.addEventListener('loadedmetadata', () => {
    if (v.videoWidth) setAspect(v.videoWidth, v.videoHeight);
    $('dur').textContent = `${fmt(v.duration)} · ${fps()} fps`; render();
  });
  const toggle = () => { if (!v.src) return; v.paused ? v.play() : v.pause(); };
  const seekTo = (t) => { v.pause(); v.currentTime = Math.max(0, Math.min(v.duration || 0, t)); };
  // step exactly one frame: land in the middle of the frame so browsers show the right one
  const stepFrames = (k) => { const f = Math.max(0, frameOf(v.currentTime) + k); seekTo((f + 0.5) / fps()); };
  const seekBy = (d) => seekTo(v.currentTime + d);
  $('play').onclick = toggle;
  $('b1').onclick = () => seekBy(-1); $('f1').onclick = () => seekBy(1);
  $('bf').onclick = () => stepFrames(-1); $('ff').onclick = () => stepFrames(1);
  const setSpeed = (s) => { v.playbackRate = s; v2.playbackRate = s; $('speed').value = String(s); };
  $('speed').onchange = (e) => setSpeed(+e.target.value);
  const stepSpeed = (d) => { const o = [...$('speed').options].map((x) => +x.value); const i = Math.max(0, Math.min(o.length - 1, o.indexOf(v.playbackRate) + d)); setSpeed(o[i]); toast(W.speedTo(o[i])); };
  const setLoop = (on) => { loopOn = on; $('loop').classList.toggle('on', on); if (on && (range.a == null || range.b == null)) toast(W.markRange); };
  $('loop').onclick = () => setLoop(!loopOn);

  // waveform for the timeline (skipped for big files: it would download the whole video)
  async function loadWave(url) {
    wave = null; drawTL();
    try {
      const head = await fetch(url, { headers: { Range: 'bytes=0-0' } });
      const total = +((head.headers.get('content-range') || '').split('/')[1] || 0);
      if (!total || total > 60e6 || ver.audio === false) return;
      const buf = await (await fetch(url)).arrayBuffer();
      const ac = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, 44100, 44100);
      const audio = await ac.decodeAudioData(buf);
      const ch = audio.getChannelData(0), N = 900, step = Math.max(1, Math.floor(ch.length / N)), peaks = new Float32Array(N);
      for (let i = 0; i < N; i++) { let m = 0; for (let j = i * step, e = Math.min(ch.length, j + step); j < e; j += 16) { const a = Math.abs(ch[j]); if (a > m) m = a; } peaks[i] = m; }
      const mx = Math.max(...peaks) || 1; wave = Array.from(peaks, (p) => p / mx); drawTL();
    } catch { wave = null; }
  }

  // ---------------------------------------------------------------- drawing on the frame
  // note coordinates go from 0 to 1 inside the video picture (not the screen), so they work at any size
  function contentRect() {
    const Wd = stage.clientWidth, H = stage.clientHeight, vw = v.videoWidth || ver?.width || 16, vh = v.videoHeight || ver?.height || 9;
    const s = Math.min(Wd / vw, H / vh), w = vw * s, h = vh * s; return { x: (Wd - w) / 2, y: (H - h) / 2, w, h };
  }
  const toNorm = (e) => { const r = ov.getBoundingClientRect(), c = contentRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left - c.x) / c.w)), Math.min(1, Math.max(0, (e.clientY - r.top - c.y) / c.h))]; };
  function paintShape(g, s, c, lw) {
    const P = ([x, y]) => [c.x + x * c.w, c.y + y * c.h];
    g.strokeStyle = s.color; g.fillStyle = s.color; g.lineWidth = lw; g.lineCap = 'round'; g.lineJoin = 'round';
    g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = lw * 1.2; g.beginPath();
    if (s.type === 'pen') { s.pts.forEach((p, i) => { const [x, y] = P(p); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke(); }
    else {
      const [x1, y1] = P(s.a), [x2, y2] = P(s.b);
      if (s.type === 'box') g.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
      else if (s.type === 'circle') { g.ellipse((x1 + x2) / 2, (y1 + y2) / 2, Math.abs(x2 - x1) / 2 || 1, Math.abs(y2 - y1) / 2 || 1, 0, 0, Math.PI * 2); g.stroke(); }
      else if (s.type === 'arrow') {
        g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
        const a = Math.atan2(y2 - y1, x2 - x1), L = lw * 5; g.beginPath();
        g.moveTo(x2, y2); g.lineTo(x2 - L * Math.cos(a - .45), y2 - L * Math.sin(a - .45)); g.lineTo(x2 - L * Math.cos(a + .45), y2 - L * Math.sin(a + .45)); g.closePath(); g.fill();
      }
    }
    g.shadowBlur = 0;
  }
  function paintPin(g, p, label, fill, c, r) {
    const x = c.x + p[0] * c.w, y = c.y + p[1] * c.h;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fillStyle = fill; g.shadowColor = 'rgba(0,0,0,.4)'; g.shadowBlur = r * .6; g.fill(); g.shadowBlur = 0;
    g.lineWidth = Math.max(2, r * .16); g.strokeStyle = '#fff'; g.stroke();
    g.fillStyle = '#fff'; g.font = `600 ${Math.round(r * .9)}px ui-monospace,Menlo,monospace`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(label, x, y + 1);
  }
  const nearNote = (n, t) => t >= n.t - 0.75 && t <= (n.t2 ?? n.t) + 0.75;
  function drawOv() {
    const dpr = window.devicePixelRatio || 1, Wd = stage.clientWidth, H = stage.clientHeight;
    if (ov.width !== Math.round(Wd * dpr) || ov.height !== Math.round(H * dpr)) { ov.width = Math.round(Wd * dpr); ov.height = Math.round(H * dpr); }
    const g = ov.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, Wd, H);
    if (!video) return;
    const c = contentRect(), t = v.currentTime, col = STCOL();
    for (const n of notes) {
      if (n.status === 'approved' && n.id !== selected) continue;
      if (!nearNote(n, t) && n.id !== selected) continue;
      if (n.id === selected || v.paused) (n.drawing || []).forEach((s) => paintShape(g, s, c, 3));
      if (n.pin) paintPin(g, n.pin, String(n.id), col[n.status] || col.open, c, 13);
    }
    draft.shapes.forEach((s) => paintShape(g, s, c, 3));
    if (live) paintShape(g, live, c, 3);
    if (draft.pin) paintPin(g, draft.pin, '+', col.open, c, 13);
  }
  ov.addEventListener('pointerdown', (e) => {
    if (!video) return;
    v.pause(); const p = toNorm(e);
    if (tool === 'pin') { draft.pin = p; refreshDraft(); drawOv(); return; }
    ov.setPointerCapture(e.pointerId);
    live = tool === 'pen' ? { type: 'pen', color, pts: [p] } : { type: tool, color, a: p, b: p };
  });
  ov.addEventListener('pointermove', (e) => {
    if (!live) return; const p = toNorm(e);
    if (live.type === 'pen') { const q = live.pts[live.pts.length - 1]; if (Math.hypot(p[0] - q[0], p[1] - q[1]) > 0.003) live.pts.push(p); } else live.b = p;
    drawOv();
  });
  function endShape() {
    if (!live) return;
    const big = live.type === 'pen' ? live.pts.length > 2 : Math.hypot(live.b[0] - live.a[0], live.b[1] - live.a[1]) > 0.015;
    const r4 = ([x, y]) => [+x.toFixed(4), +y.toFixed(4)];
    if (big) { if (live.pts) live.pts = live.pts.map(r4); else { live.a = r4(live.a); live.b = r4(live.b); } draft.shapes.push(live); }
    live = null; refreshDraft(); drawOv();
  }
  ov.addEventListener('pointerup', endShape); ov.addEventListener('pointercancel', endShape);
  const setTool = (t) => { tool = t; document.querySelectorAll('[data-tool]').forEach((b) => { b.classList.toggle('on', b.dataset.tool === t); b.setAttribute('aria-pressed', b.dataset.tool === t); }); stage.classList.toggle('tool-pin', t === 'pin'); };
  document.querySelectorAll('[data-tool]').forEach((b) => (b.onclick = () => setTool(b.dataset.tool)));
  document.querySelectorAll('.sw').forEach((b) => (b.onclick = () => { color = b.dataset.c; setSwatch(); }));
  const setSwatch = () => document.querySelectorAll('.sw').forEach((x) => { x.classList.toggle('on', x.dataset.c === color); x.setAttribute('aria-pressed', x.dataset.c === color); });
  setTool(tool); setSwatch();
  const undoShape = () => { if (draft.shapes.length) draft.shapes.pop(); else if (draft.pin) draft.pin = null; refreshDraft(); drawOv(); };
  $('undo').onclick = undoShape;
  function clearDraft() { draft = { pin: null, shapes: [] }; range = { a: null, b: null }; setLoop(false); refreshDraft(); drawOv(); drawTL(); }
  function chip(el, label, onRemove) {
    el.hidden = false; el.innerHTML = ''; el.append(document.createTextNode(label));
    const b = document.createElement('button'); b.innerHTML = X_ICON; b.title = W.remove; b.setAttribute('aria-label', W.remove); b.onclick = onRemove; el.append(b);
  }
  function refreshDraft() {
    if (range.a != null || range.b != null) chip($('rangeChip'), `${W.range} ${range.a != null ? fmt(range.a) : '?'} → ${range.b != null ? fmt(range.b) : '?'}`, () => { range = { a: null, b: null }; setLoop(false); refreshDraft(); drawTL(); });
    else $('rangeChip').hidden = true;
    const bits = []; if (draft.pin) bits.push(W.point); if (draft.shapes.length) bits.push(draft.shapes.length === 1 ? `1 ${W.drawing}` : `${draft.shapes.length} ${W.drawings}`);
    if (bits.length) chip($('drawChip'), bits.join(' + '), () => { draft = { pin: null, shapes: [] }; refreshDraft(); drawOv(); });
    else $('drawChip').hidden = true;
  }
  const markA = () => { if (!video) return; range.a = +v.currentTime.toFixed(3); if (range.b != null && range.b <= range.a) range.b = null; refreshDraft(); drawTL(); tick(); };
  const markB = () => { if (!video) return; const t = +v.currentTime.toFixed(3); if (range.a == null || t <= range.a) { toast(W.startFirst); return; } range.b = t; refreshDraft(); drawTL(); };
  $('mA').onclick = markA; $('mB').onclick = markB;

  // picture of the frame with the drawing, so the editor (or agent) sees exactly what you saw
  function snapshot(n) {
    const vw = v.videoWidth, vh = v.videoHeight; if (!vw) return null;
    const s = Math.min(1, 1280 / Math.max(vw, vh)), Wd = Math.round(vw * s), H = Math.round(vh * s);
    const cv = document.createElement('canvas'); cv.width = Wd; cv.height = H; const g = cv.getContext('2d');
    try { g.drawImage(v, 0, 0, Wd, H); } catch { return null; }
    const c = { x: 0, y: 0, w: Wd, h: H };
    (n.drawing || []).forEach((sh) => paintShape(g, sh, c, Math.max(3, Wd / 200)));
    if (n.pin) paintPin(g, n.pin, String(n.id || '+'), STCOL().open, c, Math.max(13, Wd / 40));
    try { return cv.toDataURL('image/jpeg', 0.86); } catch { return null; }
  }

  // ---------------------------------------------------------------- add a note
  $('add').onclick = async () => {
    const s = txt.value.trim(); if (!s) { txt.focus(); toast(W.writeFirst); return; }
    if (!video) return;
    if (!author) { askName(() => $('add').click()); return; }
    if (range.a != null && Math.abs(v.currentTime - range.a) > 0.02) { v.currentTime = range.a; await new Promise((r) => v.addEventListener('seeked', r, { once: true })); }
    const n = { version: ver.v, t: +(range.a ?? v.currentTime).toFixed(3), t2: range.b != null ? +range.b.toFixed(3) : null, text: s, author, browser: browserId,
      pin: draft.pin ? draft.pin.map((x) => +x.toFixed(4)) : null, drawing: draft.shapes };
    n.id = notes.reduce((m, x) => Math.max(m, x.id || 0), 0) + 1;   // best guess for the label on the picture
    n.image = snapshot(n);
    $('add').disabled = true;
    try {
      const r = await post(`/api/notes/${video.id}`, n);
      notes.push(r.note); notes.sort((a, b) => a.t - b.t || a.id - b.id);
      txt.value = ''; clearDraft(); selected = null; render(); toast(W.saved);
      if (n.image && !r.note.image) toast(W.imageFailed, { warn: true });
    } catch {} finally { $('add').disabled = false; }
  };
  txt.addEventListener('keydown', (e) => { if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') $('add').click(); if (e.key === 'Escape') txt.blur(); });

  // ---------------------------------------------------------------- list of notes
  const visible = (n) => filter === 'all' || (filter === 'pend' ? n.status === 'open' || n.status === 'still_there' || n.status === 'fixed' : n.status === 'fixed' || n.status === 'approved');
  document.querySelectorAll('#filt button').forEach((b) => (b.onclick = () => { filter = b.dataset.f; document.querySelectorAll('#filt button').forEach((x) => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); }); render(); }));
  const when = (n) => (n.t2 != null ? `${fmt(n.t)} → ${fmt(n.t2)}` : fmt(n.t));
  function goNote(n) {
    selected = n.id; seekTo(n.t);
    range = n.t2 != null ? { a: n.t, b: n.t2 } : { a: null, b: null };
    refreshDraft(); render();
  }
  function render() {
    if (!video) return;
    const L = $('notes'), typing = L.contains(document.activeElement) && document.activeElement.closest('.replybox'); L.innerHTML = '';
    const shown = notes.filter(visible);
    for (const n of shown) {
      const d = document.createElement('div'); d.className = `note st-${n.status}` + (n.id === selected ? ' picked' : ''); d.dataset.id = n.id; d.tabIndex = 0;
      const own = CFG.owner || (!!browserHash && n.browser === browserHash);
      d.innerHTML = `<div class="num" aria-hidden="true">${esc(n.id)}</div>
        <div class="nbody"><div class="nmeta"><button class="t">${esc(when(n))}</button><span class="author"></span><span>${esc(W.onV(n.version))}</span>
        <span class="label ${esc(n.status)}">${esc(W['s_' + n.status] || n.status)}${n.status === 'fixed' && n.fixed_in ? ' · v' + esc(n.fixed_in) : ''}</span></div>
        <div class="ntext"></div></div>
        ${own ? `<button class="x" title="${esc(W.remove)}" aria-label="${esc(W.remove)}">${X_ICON}</button>` : '<span></span>'}`;
      d.querySelector('.author').textContent = n.author || '';
      d.querySelector('.ntext').textContent = n.text + ((n.drawing || []).length ? '  ✎' : '');
      const body = d.querySelector('.nbody');
      const reps = (n.replies || []).filter((r) => r.text);
      if (reps.length) {
        const box = document.createElement('div'); box.className = 'replies';
        for (const r of reps) { const e = document.createElement('div'); e.className = 'reply ' + (r.kind === 'agent' ? 'agent' : ''); e.innerHTML = '<b></b> <span class="txt"></span><span class="when"></span>'; e.querySelector('b').textContent = r.author + ':'; e.querySelector('.txt').textContent = r.text; e.querySelector('.when').textContent = ago(r.at); box.append(e); }
        body.append(box);
      }
      if (n.image) { const a = document.createElement('a'); a.href = `${CFG.base}/img/${video.id}/${n.id}.jpg`; a.target = '_blank'; a.rel = 'noopener'; const im = document.createElement('img'); im.className = 'nimg'; im.loading = 'lazy'; im.alt = ''; im.src = a.href + '?m=' + Math.round(notesMtime); a.append(im); body.append(a); }
      const acts = document.createElement('div'); acts.className = 'acts';
      const mk = (label, fn, cls = 'btn small') => { const b = document.createElement('button'); b.className = cls; b.textContent = label; b.onclick = (e) => { e.stopPropagation(); fn(); }; acts.append(b); };
      if (n.status === 'fixed') { mk(W.approve, () => act(n, { action: 'status', status: 'approved' }), 'btn small primary'); mk(W.stillThere, () => act(n, { action: 'status', status: 'still_there' })); }
      else if (n.status === 'approved' || n.status === 'still_there') mk(W.reopen, () => act(n, { action: 'status', status: 'open' }), 'btn small ghost');
      // the owner (a human editor) closes the loop here; agents use the CLI / MCP
      if (CFG.owner && (n.status === 'open' || n.status === 'still_there')) mk(W.markFixed, () => act(n, { action: 'fixed', version: video.latest }), 'btn small primary');
      mk(W.reply, () => openReply(n, body), 'btn small ghost');
      body.append(acts);
      d.querySelector('.t').onclick = (e) => { e.stopPropagation(); goNote(n); };
      d.onclick = (e) => { if (e.target.closest('button,a,input')) return; goNote(n); };
      d.onkeydown = (e) => { if (e.key === 'Enter' && e.target === d) goNote(n); };
      const xb = d.querySelector('.x');
      if (xb) {
        let armed = null;
        xb.onclick = (e) => {
          e.stopPropagation();
          if (!armed) { toast(W.deleteQ); armed = setTimeout(() => (armed = null), 3000); return; }
          clearTimeout(armed); armed = null; if (selected === n.id) selected = null; act(n, { action: 'delete' });
        };
      }
      L.append(d);
      if (replying && replying.id === n.id) openReply(n, body, !!typing);   // a new note from someone else must not erase a reply being typed
    }
    const fixed = notes.filter((n) => n.status === 'fixed').length;
    $('tourBtn').hidden = !fixed || !!tour; $('tourBtn').textContent = W.checkFixes(fixed);
    $('nonotes').hidden = shown.length > 0;
    $('nonotes').textContent = notes.length ? W.noneHere : W.noNotes;
    const pend = notes.filter((n) => n.status === 'open' || n.status === 'still_there').length;
    $('count').textContent = notes.length ? W.pendingOf(pend, notes.length) : '';
    renderTour(); drawOv(); drawTL(); markCurrent();
  }
  let replying = null;
  function openReply(n, body, focus = true) {
    if (!author) { askName(() => openReply(n, body)); return; }
    if (body.querySelector('.replybox')) return;
    const f = document.createElement('form'); f.className = 'replybox';
    f.innerHTML = `<input maxlength="2000" placeholder="${esc(W.replyPh)}"><button class="btn small primary">${esc(W.send)}</button>`;
    f.onclick = (e) => e.stopPropagation();
    const i = f.querySelector('input');
    if (!replying || replying.id !== n.id) replying = { id: n.id, text: '' };
    i.value = replying.text; i.oninput = () => { replying = { id: n.id, text: i.value }; };
    f.onsubmit = async (e) => {
      e.preventDefault(); const t = i.value.trim(); if (!t) return;
      replying = null;
      try { await act(n, { action: 'reply', text: t }); } catch { replying = { id: n.id, text: t }; }
    };
    body.append(f); if (focus) i.focus();
  }
  function markCurrent() {
    const t = v.currentTime;
    document.querySelectorAll('.note').forEach((el) => { const n = notes.find((x) => x.id === +el.dataset.id); el.classList.toggle('cur', !!n && nearNote(n, t)); });
  }

  // ---------------------------------------------------------------- check fixes, one by one
  function startTour() {
    const ids = notes.filter((n) => n.status === 'fixed').map((n) => n.id);
    if (!ids.length) return; tour = { ids, i: 0 }; showTourNote();
  }
  function showTourNote() {
    const n = tour && notes.find((x) => x.id === tour.ids[tour.i]);
    if (!n) { tour = null; render(); return; }
    // show the version that has the fix, next to the one the note was written on
    const fixedIn = n.fixed_in && video.versions.some((y) => y.v === n.fixed_in) ? n.fixed_in : video.latest;
    if (ver.v !== fixedIn) { location.hash = `#/${video.id}/v${fixedIn}`; setVersion(fixedIn, false); }
    if (n.version !== ver.v && video.versions.some((y) => y.v === n.version)) setCompare(n.version);
    selected = n.id; range = n.t2 != null ? { a: n.t, b: n.t2 } : { a: null, b: null };
    const go = () => { seekTo(Math.max(0, n.t2 != null ? n.t : n.t - 0.5)); if (n.t2 != null) setLoop(true); };
    if (v.readyState >= 1) go(); else v.addEventListener('loadedmetadata', go, { once: true });
    refreshDraft(); render();
  }
  function renderTour() {
    const el = $('tour');
    const n = tour && notes.find((x) => x.id === tour.ids[tour.i]);
    if (!n) { el.hidden = true; return; }
    el.hidden = false;
    const lastReply = [...(n.replies || [])].reverse().find((r) => r.text && r.kind === 'agent') || [...(n.replies || [])].reverse().find((r) => r.text);
    el.innerHTML = `<div class="h"></div><div class="what"></div><div class="ans"></div>
      <div class="row"><button class="btn small primary" data-a="ok">${esc(W.approve)} (Y)</button><button class="btn small" data-a="again">${esc(W.stillThere)}</button><button class="btn small" data-a="play">${esc(W.playHere)}</button>${cmpVer ? `<button class="btn small" data-a="ab">${esc(W.compareAB)} (B)</button>` : ''}<button class="btn small ghost" data-a="skip">${esc(W.skip)}</button><button class="btn small ghost" data-a="end">${esc(W.stop)}</button></div>`;
    el.querySelector('.h').textContent = `${W.checking(tour.i + 1, tour.ids.length)} · #${n.id} · ${when(n)}`;
    el.querySelector('.what').textContent = n.text;
    el.querySelector('.ans').textContent = lastReply ? `${lastReply.author}: ${lastReply.text}` : '';
    el.querySelectorAll('button').forEach((b) => (b.onclick = () => tourAct(b.dataset.a)));
  }
  async function tourAct(a) {
    if (!tour) return; const n = notes.find((x) => x.id === tour.ids[tour.i]);
    if (a === 'play') { seekTo(Math.max(0, n.t - 1)); v.play(); return; }
    if (a === 'ab') { toggleAB(); return; }
    if (a === 'end') { tour = null; setLoop(false); range = { a: null, b: null }; refreshDraft(); render(); return; }
    if (a === 'ok' && n) { try { await act(n, { action: 'status', status: 'approved' }); } catch { return; } }
    if (a === 'again' && n) { try { await act(n, { action: 'status', status: 'still_there' }); } catch { return; } }
    tour.i++;
    if (tour.i >= tour.ids.length) { tour = null; setLoop(false); range = { a: null, b: null }; refreshDraft(); toast(W.allChecked); render(); return; }
    showTourNote();
  }
  $('tourBtn').onclick = startTour;

  // ---------------------------------------------------------------- timeline (waveform + notes + range)
  function drawTL() {
    const dpr = window.devicePixelRatio || 1, Wd = tl.clientWidth, H = tl.clientHeight;
    if (!Wd) return;
    if (tl.width !== Math.round(Wd * dpr) || tl.height !== Math.round(H * dpr)) { tl.width = Math.round(Wd * dpr); tl.height = Math.round(H * dpr); }
    const g = tl.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, Wd, H);
    const cs = getComputedStyle(document.documentElement), ink = cs.getPropertyValue('--text').trim(), faint = cs.getPropertyValue('--fill').trim(), acc = cs.getPropertyValue('--accent').trim();
    const d = v.duration || 0, X = (t) => (d ? (t / d) * Wd : 0), mid = 34, amp = 16, px = X(v.currentTime);
    if (range.a != null) { g.fillStyle = acc; g.globalAlpha = .16; const xa = X(range.a), xb = range.b != null ? X(range.b) : xa + 2; g.fillRect(xa, 14, Math.max(2, xb - xa), H - 14); g.globalAlpha = 1; }
    if (wave) {
      for (let i = 0; i < Wd; i += 2) {
        const p = wave[Math.floor((i / Wd) * wave.length)] || 0, h = Math.max(1, p * amp);
        g.fillStyle = ink; g.globalAlpha = i <= px ? .7 : .2; g.fillRect(i, mid - h, 1.4, h * 2);
      }
      g.globalAlpha = 1;
    } else {
      g.fillStyle = faint; g.fillRect(0, mid - 2, Wd, 4); g.fillStyle = ink; g.globalAlpha = .7; g.fillRect(0, mid - 2, px, 4); g.globalAlpha = 1;
    }
    const col = STCOL();
    for (const n of notes) {
      if (!visible(n) && n.id !== selected) continue;
      const x = X(n.t); g.fillStyle = n.status === 'fixed' ? ink : col[n.status] || col.open;
      if (n.t2 != null) { g.globalAlpha = .4; g.fillRect(x, 4, Math.max(2, X(n.t2) - x), 6); g.globalAlpha = 1; }
      g.beginPath(); g.arc(x, 7, n.id === selected ? 6 : 4.5, 0, Math.PI * 2); g.fill();
    }
    if (d) { g.fillStyle = acc; g.fillRect(px - 1, 14, 2, H - 14); }
  }
  {
    let scrub = false;
    const tlT = (e) => { const r = tl.getBoundingClientRect(); return ((e.clientX - r.left) / r.width) * (v.duration || 0); };
    tl.addEventListener('pointerdown', (e) => {
      if (!v.duration) return; const r = tl.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      if (y < 16) { const hit = notes.filter(visible).find((n) => Math.abs((n.t / v.duration) * r.width - x) < 9); if (hit) { goNote(hit); return; } }
      scrub = true; tl.setPointerCapture(e.pointerId); seekTo(tlT(e));
    });
    tl.addEventListener('pointermove', (e) => { if (scrub) seekTo(tlT(e)); });
    tl.addEventListener('pointerup', () => (scrub = false)); tl.addEventListener('pointercancel', () => (scrub = false));
  }
  window.addEventListener('resize', () => { drawOv(); drawTL(); });

  // ---------------------------------------------------------------- help and shortcuts
  $('helpSteps').innerHTML = W.steps.map((s) => `<li>${s}</li>`).join('');
  $('keys').innerHTML = W.keys.map(([k, d]) => `<tr><td>${k.split(' ').map((x) => (x.length <= 6 && x !== '/' && x !== '·' && x !== '+' ? `<kbd>${esc(x)}</kbd>` : esc(x))).join(' ')}</td><td>${esc(d)}</td></tr>`).join('');
  $('helpBtn').onclick = () => $('helpSheet').showModal(); $('helpClose').onclick = () => $('helpSheet').close();
  const sortedNotes = () => notes.filter(visible).sort((a, b) => a.t - b.t);
  document.addEventListener('keydown', (e) => {
    if (/TEXTAREA|INPUT|SELECT/.test(e.target.tagName)) return;
    const k = e.key, K = k.toLowerCase();
    if (document.querySelector('dialog[open]')) { if (k === '?') $('helpSheet').close(); return; }
    if (k === 'Escape') { clearDraft(); return; }
    if (k === '?') { $('helpSheet').showModal(); return; }
    if (!video) return;
    if ((e.metaKey || e.ctrlKey) && K === 'z') { e.preventDefault(); undoShape(); return; }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.code === 'Space' || K === 'k') { e.preventDefault(); toggle(); return; }
    if (k === 'ArrowLeft') { e.preventDefault(); e.shiftKey ? seekBy(-1) : stepFrames(-1); return; }
    if (k === 'ArrowRight') { e.preventDefault(); e.shiftKey ? seekBy(1) : stepFrames(1); return; }
    if (k === '[') return stepSpeed(-1);
    if (k === ']') return stepSpeed(1);
    if (k === '\\') return setLoop(!loopOn);
    if (K === 'i') return markA();
    if (K === 'o') return markB();
    if (k === ',' || k === '.') {
      const L = sortedNotes(), t = v.currentTime;
      const n = k === '.' ? L.find((x) => x.t > t + 0.02) : [...L].reverse().find((x) => x.t < t - 0.02);
      if (n) goNote(n); return;
    }
    if (K === 'n') { e.preventDefault(); v.pause(); txt.focus(); return; }
    const tools = { v: 'pin', p: 'pen', a: 'arrow', r: 'box', e: 'circle' };
    if (tools[K]) return setTool(tools[K]);
    if (K === 'b') return toggleAB();
    if (K === 'y' && tour) return tourAct('ok');
    if (K === 'm') { v.muted = !v.muted; toast(v.muted ? W.mutedOn : W.mutedOff); return; }
    if (K === 'f') { document.fullscreenElement ? document.exitFullscreen() : stage.requestFullscreen?.(); return; }
  });

  // ---------------------------------------------------------------- start
  showWho();
  $('h1').textContent = CFG.title;
  const start = () => loadProject().then(route).catch(() => { toast(W.loadFailed, { warn: true, ms: 6000 }); setTimeout(start, 5000); });
  start();
})();
