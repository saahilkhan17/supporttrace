const $ = id => document.getElementById(id);

const mqlDark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
let currentCase = null;
let currentInv = null;
let scenarioCache = null;

function isDarkTheme(){
  const explicit = document.documentElement.dataset.theme;
  if (explicit === 'dark') return true;
  if (explicit === 'light') return false;
  return Boolean(mqlDark && mqlDark.matches);
}
function syncThemeToggle(){
  const dark = isDarkTheme();
  const label = dark ? 'Paper theme' : 'Night theme';
  const shortLabel = dark ? 'Paper' : 'Night';
  const ariaLabel = dark ? 'Switch to paper (light) theme' : 'Switch to night (dark) theme';
  const mainBtn = $('themeToggle');
  if (mainBtn){
    mainBtn.textContent = label;
    mainBtn.setAttribute('aria-pressed', String(dark));
    mainBtn.setAttribute('aria-label', ariaLabel);
  }
  document.querySelectorAll('.theme-toggle-inline').forEach(btn => {
    btn.textContent = shortLabel;
    btn.setAttribute('aria-pressed', String(dark));
    btn.setAttribute('aria-label', ariaLabel);
  });
}
function toggleTheme(){
  const dark = !isDarkTheme();
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  try{ localStorage.setItem('st-theme', dark ? 'dark' : 'light'); }catch(e){}
  syncThemeToggle();
}
if (mqlDark && typeof mqlDark.addEventListener === 'function'){
  mqlDark.addEventListener('change', () => {
    if (!document.documentElement.dataset.theme) syncThemeToggle();
  });
}

function esc(s){
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function debounce(fn, ms = 200){
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}
function setBusy(el, busy){
  if (!el) return;
  if (busy) el.setAttribute('aria-busy', 'true');
  else el.removeAttribute('aria-busy');
}
function setBtnBusy(btn, busy, busyLabel, idleLabel){
  if (!btn) return;
  if (busy){
    if (!btn.dataset.idleLabel) btn.dataset.idleLabel = idleLabel ?? btn.textContent;
    btn.disabled = true;
    btn.classList.add('is-busy');
    btn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>${esc(busyLabel)}</span>`;
  } else {
    btn.disabled = false;
    btn.classList.remove('is-busy');
    btn.textContent = idleLabel ?? btn.dataset.idleLabel ?? btn.textContent;
  }
}

function showToast(message, kind = 'info', timeout = 4500){
  const region = $('toastRegion');
  if (!region) return;
  const el = document.createElement('div');
  el.className = 'toast' + (kind !== 'info' ? ' ' + kind : '');
  el.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  el.innerHTML = `<span class="toast-msg">${esc(message)}</span><button type="button" class="toast-close" aria-label="Dismiss notification">&times;</button>`;
  const close = () => { if (el.parentNode) el.parentNode.removeChild(el); };
  el.querySelector('.toast-close').addEventListener('click', close);
  region.appendChild(el);
  if (timeout > 0) setTimeout(close, timeout);
}

const ICONS = {
  inbox: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>',
  search: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>',
  book: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19V6a2 2 0 0 1 2-2h13v13H6a2 2 0 0 0-2 2Zm0 0a2 2 0 0 0 2 2h13"/></svg>',
  flask: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6M10 3v6L4.5 19a2 2 0 0 0 1.8 3h11.4a2 2 0 0 0 1.8-3L14 9V3"/></svg>',
  pulse: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2-5 4 10 2-5h6"/></svg>',
  alert: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4M12 17h.01M10.3 3.9 2.2 18a2 2 0 0 0 1.7 3h16.2a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>'
};

function emptyState({icon = 'inbox', title, text, ctaLabel, ctaAction, compact = false, panel = true}){
  const cls = `${panel ? 'panel ' : ''}empty-state${compact ? ' compact' : ''}`;
  const btn = ctaLabel && ctaAction ? `<button class="btn" type="button" onclick="${ctaAction}">${esc(ctaLabel)}</button>` : '';
  return `<div class="${cls}"><div class="empty-glyph" aria-hidden="true">${ICONS[icon] || ICONS.inbox}</div><h3>${esc(title)}</h3><p>${esc(text)}</p>${btn}</div>`;
}
function errorState({title = 'Could not load data', message, retryAction, panel = true}){
  const cls = `${panel ? 'panel ' : ''}empty-state error-state compact`;
  const btn = retryAction ? `<button class="btn" type="button" onclick="${retryAction}">Retry</button>` : '';
  return `<div class="${cls}" role="alert"><div class="empty-glyph" aria-hidden="true">${ICONS.alert}</div><h3>${esc(title)}</h3><p>${esc(message || 'Please check that the server is running and try again.')}</p>${btn}</div>`;
}
function skeletonStats(n = 4){
  return Array.from({length:n}, () => '<div class="skeleton-stat" aria-hidden="true"><span class="skeleton sk-num"></span><span class="skeleton sk-lbl"></span></div>').join('');
}
function skeletonRows(n = 3, withBtn = false){
  return Array.from({length:n}, () => `<div class="skeleton-row" aria-hidden="true"><span class="skeleton sk-title"></span><span class="skeleton sk-line"></span><span class="skeleton sk-line short"></span>${withBtn ? '<span class="skeleton sk-btn"></span>' : ''}</div>`).join('');
}
function skeletonLines(n = 4){
  return `<div aria-hidden="true" style="display:grid;gap:10px;padding:6px 0">${Array.from({length:n}, (_, i) => `<span class="skeleton sk-line${i % 2 ? ' short' : ''}"></span>`).join('')}</div>`;
}

function clearCaseSearch(){
  const input = $('caseSearch');
  if (input){ input.value = ''; input.focus(); }
  loadCases();
}
function clearKbSearch(){
  const input = $('kbSearch');
  if (input){ input.value = ''; input.focus(); }
  loadKnowledge();
}

function show(name, push = true, focusHeading = true){
  const valid = ['overview', 'cases', 'workspace', 'knowledge', 'evaluation'];
  const target = valid.includes(name) ? name : 'overview';
  if (push){
    const u = new URL(location.href);
    u.searchParams.set('screen', target);
    if (target !== 'workspace') u.searchParams.delete('case');
    history.pushState({}, '', u);
  }
  document.querySelectorAll('.screen').forEach(s => { s.hidden = s.id !== 'screen-' + target; });
  document.querySelectorAll('.navbtn').forEach(b => {
    const on = b.dataset.screen === target;
    b.classList.toggle('active', on);
    if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  if (focusHeading){
    const heading = document.querySelector(`#screen-${target} h1`);
    if (heading) heading.focus({preventScroll: false});
  }
  if (target === 'overview') loadOverview();
  if (target === 'cases') loadCases();
  if (target === 'knowledge') loadKnowledge();
  if (target === 'evaluation') loadEvaluation();
}

async function api(path, opts){
  const r = await fetch(path, {headers:{'Content-Type':'application/json'}, ...opts});
  if (!r.ok){
    const t = await r.json().catch(() => ({}));
    throw new Error(t.detail || ('HTTP ' + r.status));
  }
  return r.json();
}

function statusClass(s){
  return {verified:'ok', approved:'ok', escalated:'bad', rejected:'bad', verification_failed:'bad', needs_more:'warn', awaiting_review:''}[s] ?? '';
}

async function loadOverview(){
  const statsEl = $('stats');
  const activityEl = $('activity');
  const traceEl = $('trace');
  setBusy(statsEl, true); setBusy(activityEl, true); setBusy(traceEl, true);
  statsEl.innerHTML = skeletonStats(4);
  activityEl.innerHTML = skeletonLines(4);
  traceEl.innerHTML = skeletonLines(3);
  try{
    const d = await api('/api/dashboard');
    statsEl.innerHTML = [
      ['Total support cases', d.total_cases],
      ['Open investigations', (d.open || 0) + (d.investigating || 0)],
      ['Resolved cases', d.resolved],
      ['Escalated cases', d.escalated]
    ].map(([k, v]) => `<div class="stat"><b>${esc(v ?? 0)}</b><span>${esc(k)}</span></div>`).join('');

    const ringWrap = $('dashRingWrap');
    const ringText = $('dashRingText');
    const ringTotal = d.total_cases || 0;
    if (ringWrap) ringWrap.dataset.progress = String(ringTotal ? (d.resolved || 0) / ringTotal : 0);
    if (ringText) ringText.textContent = ringTotal
      ? `${d.resolved} of ${ringTotal} cases resolved — the ring closes when every case is verified resolved.`
      : 'No cases yet — the ring closes as cases are verified resolved.';

    if (d.latest_steps && d.latest_steps.length){
      traceEl.className = 'panel trace';
      traceEl.innerHTML = d.latest_steps.slice(0, 6).map(s => `<li><b>${esc(s.node)}</b> — ${esc(s.detail)}</li>`).join('');
    } else {
      traceEl.className = 'panel trace';
      traceEl.innerHTML = '<li>Waiting for the first investigation. Open a case to see tool calls and steps here.</li>';
    }

    if (d.recent_activity && d.recent_activity.length){
      activityEl.className = 'panel activity-list';
      activityEl.innerHTML = d.recent_activity.map(a => `
        <div class="activity-row">
          <button type="button" class="activity-btn" onclick="openCase('${esc(a.case_id)}')">
            <span class="pill ${statusClass(a.status)}">${esc((a.status || '').replace(/_/g, ' '))}</span>
            <span class="activity-cause">${esc(a.root_cause || 'Insufficient evidence')}</span>
          </button>
          <span class="activity-meta">${Math.round((a.confidence || 0) * 100)}% conf</span>
        </div>`).join('');
    } else {
      activityEl.className = 'panel';
      activityEl.innerHTML = emptyState({
        icon: 'pulse',
        title: 'No investigation activity yet',
        text: 'Create a support case and run an investigation to populate your recent timeline.',
        ctaLabel: 'Open a support case',
        ctaAction: "show('cases')",
        compact: true,
        panel: false
      });
    }
  }catch(e){
    statsEl.innerHTML = '';
    activityEl.className = 'panel';
    activityEl.innerHTML = errorState({title:'Could not load overview', message:e.message, retryAction:'loadOverview()', panel:false});
    traceEl.innerHTML = '<li>Trace unavailable until dashboard data loads.</li>';
    showToast('Failed to load overview: ' + e.message, 'error');
  }finally{
    setBusy(statsEl, false); setBusy(activityEl, false); setBusy(traceEl, false);
  }
}

async function loadScenarios(){
  try{
    const s = await api('/api/scenarios');
    scenarioCache = s;
    const sel = $('caseScenario');
    const prev = sel.value;
    sel.innerHTML = '<option value="">None — write a free-text case</option>' +
      s.map(x => `<option value="${esc(x.id)}">${esc(x.title)} (${esc(x.severity)})</option>`).join('');
    if (prev) sel.value = prev;
  }catch(e){
    showToast('Could not load reproducible scenarios: ' + e.message, 'warn');
  }
}

async function loadCases(){
  const listEl = $('caseList');
  const rawQ = $('caseSearch').value.trim();
  setBusy(listEl, true);
  listEl.innerHTML = skeletonRows(3, true);
  try{
    const cases = await api('/api/cases?q=' + encodeURIComponent(rawQ));
    if (cases.length){
      listEl.innerHTML = cases.map(c => `
        <article class="row">
          <div class="row-head">
            <strong>${esc(c.title)}</strong>
            <span class="pill sev-${esc(c.severity)}">${esc(c.severity)}</span>
            <span class="pill">${esc(c.status)}</span>
            <span class="pill">${esc(c.category)}</span>
          </div>
          <p>${esc(c.description)}</p>
          <button class="btn" type="button" onclick="openCase('${esc(c.id)}')">Open workspace</button>
        </article>`).join('');
    } else if (rawQ){
      listEl.innerHTML = emptyState({
        icon: 'search',
        title: `No cases match “${rawQ}”`,
        text: 'Try another keyword like order, 401, timeout, or clear your search to view all cases.',
        ctaLabel: 'Clear search',
        ctaAction: 'clearCaseSearch()'
      });
    } else {
      listEl.innerHTML = emptyState({
        icon: 'inbox',
        title: 'No support cases yet',
        text: 'Submit the form to log a customer issue or load one of the 15 reproducible failure scenarios.',
        ctaLabel: 'Focus new case form',
        ctaAction: "document.getElementById('caseTitle').focus()"
      });
    }
  }catch(e){
    listEl.innerHTML = errorState({title:'Could not load cases', message:e.message, retryAction:'loadCases()'});
    showToast('Failed to load cases: ' + e.message, 'error');
  }finally{
    setBusy(listEl, false);
  }
}

async function openCase(id, push = true, focusHeading = true){
  show('workspace', push, focusHeading);
  const u = new URL(location.href);
  u.searchParams.set('case', id);
  history.replaceState({}, '', u);
  $('wsEmpty').hidden = true;
  $('wsBody').hidden = false;
  setBusy($('wsBody'), true);
  $('wsCaseMeta').textContent = 'Loading case…';
  $('wsCaseTitle').textContent = 'Opening investigation workspace…';
  $('wsCaseDesc').textContent = '';
  $('hypList').innerHTML = skeletonRows(2);
  $('stepList').innerHTML = skeletonLines(3);
  $('evidenceList').innerHTML = skeletonRows(2);
  $('diagnosisPanel').hidden = true;
  $('verifyResult').innerHTML = '';
  try{
    currentCase = await api('/api/cases/' + encodeURIComponent(id));
    $('wsCaseMeta').textContent = `${currentCase.severity} · ${currentCase.category} · ${currentCase.status}`;
    $('wsCaseTitle').textContent = currentCase.title;
    $('wsCaseDesc').textContent = currentCase.description;
    const inv = currentCase.investigations && currentCase.investigations[0];
    if (inv){
      currentInv = inv.id;
      renderInvestigation(inv);
    } else {
      currentInv = null;
      renderInvestigation(null);
    }
  }catch(e){
    currentCase = null;
    currentInv = null;
    $('wsBody').hidden = true;
    $('wsEmpty').hidden = false;
    showToast('Could not open case: ' + e.message, 'error');
  }finally{
    setBusy($('wsBody'), false);
  }
}

function renderInvestigation(inv){
  if (inv && inv.hypotheses && inv.hypotheses.length){
    $('hypList').innerHTML = inv.hypotheses.map(h => `<div class="row"><strong>${esc(h.id)}.</strong> ${esc(h.text)}</div>`).join('');
  } else {
    $('hypList').innerHTML = emptyState({
      icon: 'flask',
      title: 'No hypotheses yet',
      text: 'Run the investigation to classify the issue and generate testable hypotheses.',
      compact: true
    });
  }

  if (inv && inv.steps && inv.steps.length){
    $('stepList').innerHTML = inv.steps.map(s => `<li><b>${esc(s.node)}</b> — ${esc(s.detail)}</li>`).join('');
  } else {
    $('stepList').innerHTML = '<li>Waiting for the investigation to run.</li>';
  }

  if (inv && inv.evidence && inv.evidence.length){
    $('evidenceList').innerHTML = inv.evidence.map(e => `
      <div class="row">
        <div class="row-head">
          <span class="pill">${esc(e.type)}</span>
          <span class="pill ${e.stance === 'supports' ? 'ok' : e.stance === 'contradicts' ? 'bad' : ''}">${esc(e.stance)}</span>
          <span class="kb-meta">${esc(e.source)}${e.request_id ? ' · ' + esc(e.request_id) : ''}</span>
        </div>
        <p class="ev-code">${esc(e.content)}</p>
      </div>`).join('');
  } else {
    $('evidenceList').innerHTML = emptyState({
      icon: 'search',
      title: 'No evidence collected yet',
      text: 'Log hits, API responses, read-only SQL rows and docs will appear here once you investigate.',
      compact: true
    });
  }

  if (inv && inv.diagnosis && inv.diagnosis.root_cause){
    $('diagnosisPanel').hidden = false;
    $('diagRoot').textContent = inv.diagnosis.root_cause;
    const statusPill = $('diagStatusPill');
    statusPill.className = 'pill ' + statusClass(inv.status);
    statusPill.textContent = (inv.status || '').replace(/_/g, ' ');
    const pct = Math.round((inv.confidence || 0) * 100);
    const barCls = inv.status === 'verified' ? 'confbar is-ok' : 'confbar';
    const ai = inv.diagnosis.ai || null;
    const aiHtml = ai ? `
      <div class="ai-plane">
        <span>AI Security Plane:
          <strong>${ai.mode === 'llm' ? 'LLM' + (ai.model ? ' (' + esc(ai.model) + ')' : '') : 'deterministic (no LLM key)'}</strong> ·
          injection findings: ${((ai.findings || []).length)} ·
          secrets redacted: ${Object.values(ai.redactions || {}).reduce((a, b) => a + b, 0)} ·
          tool calls audited: ${((ai.tool_calls || []).length)} ·
          grounded: ${ai.grounded === false ? 'rejected' : 'ok'}
        </span>
        ${ai.summary ? `<p>${esc(ai.summary)}</p>` : ''}
      </div>` : '';
    $('diagMeta').innerHTML = `
      <div class="conf-wrap">
        <span>Evidence-derived confidence: <strong>${pct}%</strong></span>
        ${inv.diagnosis.error_code ? `<span>Error code: <code>${esc(inv.diagnosis.error_code)}</code></span>` : ''}
      </div>
      <div class="${barCls}" role="img" aria-label="Confidence ${pct} percent"><i style="transform:scaleX(${pct / 100})"></i></div>
      ${aiHtml}`;
    $('diagRec').textContent = (inv.recommendation || {}).action || '—';
    $('diagAlt').textContent = inv.diagnosis.alternative_explanations?.length
      ? 'Alternatives considered: ' + inv.diagnosis.alternative_explanations.join(' ')
      : '';
    $('diagUnc').textContent = inv.diagnosis.uncertainties?.length
      ? 'Unresolved: ' + inv.diagnosis.uncertainties.join(' ')
      : '';
  } else {
    $('diagnosisPanel').hidden = true;
  }
}

async function runInvestigation(){
  if (!currentCase){
    showToast('Open a case before running an investigation.', 'warn');
    return;
  }
  const btn = $('investigateBtn');
  setBtnBusy(btn, true, 'Investigating…', 'Investigate');
  setBusy($('wsBody'), true);
  $('wsProgress').hidden = false;
  $('wsProgressText').textContent = 'Classifying, testing hypotheses and collecting evidence…';
  try{
    const inv = await api(`/api/cases/${encodeURIComponent(currentCase.id)}/investigate`, {method:'POST'});
    currentInv = inv.id;
    renderInvestigation(inv);
    $('verifyResult').innerHTML = '';
    $('wsCaseMeta').textContent = `${currentCase.severity} · ${currentCase.category} · Awaiting Review`;
    showToast('Investigation complete — ready for review.', 'ok');
  }catch(e){
    $('verifyResult').innerHTML = `<p><span class="pill bad">investigation failed</span> ${esc(e.message)}</p>`;
    showToast('Investigation failed: ' + e.message, 'error');
  }finally{
    setBtnBusy(btn, false, 'Investigating…', 'Investigate');
    setBusy($('wsBody'), false);
    $('wsProgress').hidden = true;
  }
}

async function review(action){
  if (!currentInv){
    $('verifyResult').innerHTML = '<p><span class="pill bad">no investigation</span> Run the investigation first, then review it here.</p>';
    showToast('Run the investigation before reviewing.', 'warn');
    return;
  }
  const buttons = Array.from(document.querySelectorAll('#reviewActions button'));
  const clicked = buttons.find(b => b.dataset.action === action);
  buttons.forEach(b => { b.disabled = true; });
  if (clicked) setBtnBusy(clicked, true, action === 'approve_resolution' ? 'Verifying…' : 'Saving…');
  try{
    const res = await api(`/api/investigations/${encodeURIComponent(currentInv)}/review`, {
      method:'POST',
      body: JSON.stringify({action, comment: $('reviewComment').value})
    });
    renderInvestigation(res.investigation);
    const parts = [];
    if (res.verification){
      const ok = Boolean(res.verification.passed);
      parts.push(`<p><span class="pill ${ok ? 'ok' : 'bad'}">verification ${ok ? 'passed' : 'failed'}</span> Probe <code>${esc(res.verification.probe)}</code> → HTTP ${esc(res.verification.status)}</p>`);
    }
    if (res.investigation.status === 'verified'){
      parts.push('<p><span class="pill ok">saved</span> Resolution verified and added to the knowledge base.</p>');
      if (currentCase) $('wsCaseMeta').textContent = `${currentCase.severity} · ${currentCase.category} · Resolved`;
      showToast('Resolution verified and saved to knowledge base.', 'ok');
    } else if (res.investigation.status === 'approved'){
      showToast('Diagnosis approved. You can now verify the resolution.', 'ok');
    } else if (res.investigation.status === 'escalated'){
      if (currentCase) $('wsCaseMeta').textContent = `${currentCase.severity} · ${currentCase.category} · Escalated`;
      showToast('Investigation escalated.', 'warn');
    } else {
      showToast('Review decision recorded.', 'info');
    }
    $('verifyResult').innerHTML = parts.join('');
  }catch(e){
    $('verifyResult').innerHTML = `<p><span class="pill bad">not done</span> ${esc(e.message)}</p>`;
    showToast('Review action failed: ' + e.message, 'error');
  }finally{
    if (clicked) setBtnBusy(clicked, false);
    buttons.forEach(b => { b.disabled = false; });
  }
}

async function loadKnowledge(){
  const listEl = $('kbList');
  const rawQ = $('kbSearch').value.trim();
  setBusy(listEl, true);
  listEl.innerHTML = skeletonRows(3);
  try{
    const rows = await api('/api/knowledge?q=' + encodeURIComponent(rawQ));
    if (rows.length){
      listEl.innerHTML = rows.map(a => `
        <article class="row">
          <div class="row-head">
            <strong>${esc(a.title)}</strong>
            <span class="pill ok">${esc(a.verification_status)}</span>
            ${(a.tags || []).filter(Boolean).map(t => `<span class="pill">${esc(t)}</span>`).join('')}
          </div>
          <p><strong>Symptoms:</strong> ${esc(a.symptoms)}</p>
          <p><strong>Verified resolution:</strong> ${esc(a.verified_resolution)}</p>
          <p class="kb-meta">${(a.evidence_ids || []).length} evidence items from source case ${esc(a.source_case_id || '—')}</p>
        </article>`).join('');
    } else if (rawQ){
      listEl.innerHTML = emptyState({
        icon: 'search',
        title: `No articles match “${rawQ}”`,
        text: 'Try searching for another term like token, timeout, webhook, or clear your search.',
        ctaLabel: 'Clear search',
        ctaAction: 'clearKbSearch()'
      });
    } else {
      listEl.innerHTML = emptyState({
        icon: 'book',
        title: 'No verified knowledge articles yet',
        text: 'Approve a diagnosis and verify its resolution probe in the workspace to publish an article here.',
        ctaLabel: 'Open support cases',
        ctaAction: "show('cases')"
      });
    }
  }catch(e){
    listEl.innerHTML = errorState({title:'Could not load knowledge articles', message:e.message, retryAction:'loadKnowledge()'});
    showToast('Failed to load knowledge base: ' + e.message, 'error');
  }finally{
    setBusy(listEl, false);
  }
}

async function loadEvaluation(){
  const summaryEl = $('evalSummary');
  const listEl = $('evalList');
  setBusy(summaryEl, true); setBusy(listEl, true);
  listEl.innerHTML = skeletonRows(4);
  try{
    const d = await api('/api/evaluations');
    if (d.total && d.runs && d.runs.length){
      const rcOk = d.runs.filter(r => r.root_cause_correct).length;
      const evOk = d.runs.filter(r => r.evidence_grounded).length;
      const avgMs = Math.round(d.runs.reduce((acc, r) => acc + (r.duration_ms || 0), 0) / d.runs.length);
      summaryEl.innerHTML = [
        [`${d.passed}/${d.total}`, 'scenarios passed'],
        [`${rcOk}/${d.total}`, 'root cause accurate'],
        [`${evOk}/${d.total}`, 'evidence grounded'],
        [`${avgMs} ms`, 'avg scenario time']
      ].map(([v, k]) => `<div class="stat"><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join('');
    } else {
      summaryEl.innerHTML = '';
    }

    if (d.runs && d.runs.length){
      listEl.innerHTML = d.runs.map(r => `
        <div class="row eval-row">
          <div class="eval-id">${esc(r.scenario_id)}</div>
          <div class="eval-checks">
            <span class="pill ${r.passed ? 'ok' : 'bad'}">${r.passed ? 'passed' : 'failed'}</span>
            <span class="pill ${r.root_cause_correct ? 'ok' : 'bad'}">root cause ${r.root_cause_correct ? '✓' : '✗'}</span>
            <span class="pill ${r.evidence_grounded ? 'ok' : 'bad'}">evidence ${r.evidence_grounded ? '✓' : '✗'}</span>
            <span class="pill ${r.verification_ok ? 'ok' : 'bad'}">verification ${r.verification_ok ? '✓' : '✗'}</span>
          </div>
          <p class="eval-detail">
            <span class="eval-detail-text">${esc(r.details)}</span>
            <span class="eval-dur">${esc(r.duration_ms)} ms</span>
          </p>
        </div>`).join('');
    } else {
      listEl.innerHTML = emptyState({
        icon: 'flask',
        title: 'No evaluation run yet',
        text: 'Run all 15 reproducible scenarios end to end to score root-cause accuracy, evidence grounding, and verification.',
        ctaLabel: 'Run all 15 scenarios',
        ctaAction: 'runEvaluation()'
      });
    }
  }catch(e){
    summaryEl.innerHTML = '';
    listEl.innerHTML = errorState({title:'Could not load evaluation results', message:e.message, retryAction:'loadEvaluation()'});
    showToast('Failed to load evaluations: ' + e.message, 'error');
  }finally{
    setBusy(summaryEl, false); setBusy(listEl, false);
  }
}

async function runEvaluation(){
  const btn = $('evalBtn');
  setBtnBusy(btn, true, 'Running 15 scenarios…', 'Run all 15 scenarios');
  setBusy($('evalList'), true);
  try{
    const res = await api('/api/evaluations/run', {method:'POST'});
    await loadEvaluation();
    showToast(`Evaluation finished: ${res.passed}/${res.total} scenarios passed.`, res.passed === res.total ? 'ok' : 'warn');
  }catch(e){
    $('evalSummary').innerHTML = '';
    $('evalList').innerHTML = errorState({title:'Evaluation run failed', message:e.message, retryAction:'runEvaluation()'});
    showToast('Evaluation run failed: ' + e.message, 'error');
  }finally{
    setBtnBusy(btn, false, 'Running 15 scenarios…', 'Run all 15 scenarios');
    setBusy($('evalList'), false);
  }
}

$('caseForm').addEventListener('submit', async e => {
  e.preventDefault();
  const errEl = $('caseFormError');
  const submitBtn = $('caseSubmitBtn');
  errEl.hidden = true;
  errEl.textContent = '';

  const sid = $('caseScenario').value;
  const titleInput = $('caseTitle').value.trim();
  const descInput = $('caseDesc').value.trim();

  if (!sid && (!titleInput || !descInput)){
    errEl.textContent = 'Enter a title and description, or pick a reproducible scenario.';
    errEl.hidden = false;
    return;
  }

  setBtnBusy(submitBtn, true, 'Creating case…', 'Create case');
  try{
    let sc = null;
    if (sid){
      const list = scenarioCache || await api('/api/scenarios');
      scenarioCache = list;
      sc = list.find(s => s.id === sid) || null;
    }
    const created = await api('/api/cases', {
      method:'POST',
      body: JSON.stringify({
        title: sc ? sc.title : titleInput,
        description: sc ? sc.symptom : descInput,
        severity: sc ? sc.severity : $('caseSeverity').value,
        category: sc ? sc.category : 'General',
        scenario_id: sid || null
      })
    });
    e.target.reset();
    showToast(`Created case: ${created.title}`, 'ok');
    await loadCases();
    await openCase(created.id);
  }catch(err){
    errEl.textContent = 'Could not create case: ' + err.message;
    errEl.hidden = false;
    showToast('Could not create case: ' + err.message, 'error');
  }finally{
    setBtnBusy(submitBtn, false, 'Creating case…', 'Create case');
  }
});

$('caseSearch').addEventListener('input', debounce(loadCases, 200));
$('kbSearch').addEventListener('input', debounce(loadKnowledge, 200));

window.addEventListener('popstate', () => {
  const u = new URL(location.href);
  const screen = u.searchParams.get('screen') || 'overview';
  const cid = u.searchParams.get('case');
  if (cid && screen === 'workspace') openCase(cid, false, false);
  else show(screen, false, false);
});

(async () => {
  syncThemeToggle();
  const wrap = $('simStateWrap');
  const label = $('simState');
  try{
    const h = await api('/api/tools/health');
    const st = (h && h.sim && h.sim.body && h.sim.body.status) || 'ok';
    wrap.className = 'sim-state is-ok';
    label.textContent = 'simulated app: ' + st;
  }catch{
    wrap.className = 'sim-state is-error';
    label.textContent = 'simulated app: unreachable';
  }
  await loadScenarios();
  const u = new URL(location.href);
  const screen = u.searchParams.get('screen') || 'overview';
  const cid = u.searchParams.get('case');
  if (screen === 'workspace' && cid){
    await openCase(cid, false, false);
  } else if (screen !== 'overview'){
    show(screen, false, false);
  } else {
    loadOverview();
  }
})();
