const $ = id => document.getElementById(id);
function toggleTheme(){
  const dark = document.documentElement.dataset.theme !== 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  try{ localStorage.setItem('st-theme', dark ? 'dark' : 'light'); }catch(e){}
  $('themeToggle').textContent = dark ? 'Paper theme' : 'Night theme';
}
try{ if (document.documentElement.dataset.theme === 'dark') document.addEventListener('DOMContentLoaded', () => { const b = $('themeToggle'); if (b) b.textContent = 'Paper theme'; }); }catch(e){}
let currentCase = null, currentInv = null;

function show(name, push = true){
  if (push){
    const u = new URL(location.href);
    u.searchParams.set('screen', name);
    if (name !== 'workspace') u.searchParams.delete('case');
    history.pushState({}, '', u);
  }
  document.querySelectorAll('.screen').forEach(s => s.hidden = s.id !== 'screen-' + name);
  document.querySelectorAll('.navbtn').forEach(b => {
    const on = b.dataset.screen === name;
    b.classList.toggle('active', on);
    if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  if (name === 'overview') loadOverview();
  if (name === 'cases') loadCases();
  if (name === 'knowledge') loadKnowledge();
  if (name === 'evaluation') loadEvaluation();
}
async function api(path, opts){
  const r = await fetch(path, {headers:{'Content-Type':'application/json'}, ...opts});
  if (!r.ok){ const t = await r.json().catch(()=>({})); throw new Error(t.detail || ('HTTP ' + r.status)); }
  return r.json();
}
async function loadOverview(){
  const d = await api('/api/dashboard');
  $('stats').innerHTML = [
    ['Total support cases', d.total_cases], ['Open investigations', d.open + d.investigating],
    ['Resolved cases', d.resolved], ['Escalated cases', d.escalated]
  ].map(([k,v]) => `<div class="stat"><b>${v}</b><span>${k}</span></div>`).join('');
  $('trace').innerHTML = d.latest_steps && d.latest_steps.length
    ? d.latest_steps.slice(0,6).map(s => `<li><b style="color:var(--ink);font-weight:500">${esc(s.node)}</b> — ${esc(s.detail)}</li>`).join('')
    : '<li>Waiting for the first investigation. Open a case to run one.</li>';
  $('activity').innerHTML = d.recent_activity.length
    ? d.recent_activity.map(a => `<p style="margin:6px 0"><span class="pill ${statusClass(a.status)}">${esc(a.status)}</span> ${esc(a.root_cause || '—')} <span class="kb-meta">confidence ${Math.round((a.confidence||0)*100)}%</span></p>`).join('')
    : '<p style="color:var(--muted)">No investigations yet. Open a case to run one.</p>';
}
async function loadScenarios(){
  const s = await api('/api/scenarios');
  $('caseScenario').innerHTML = '<option value="">None — write a free-text case</option>' +
    s.map(x => `<option value="${x.id}">${esc(x.title)} (${x.severity})</option>`).join('');
}
async function loadCases(){
  const q = encodeURIComponent($('caseSearch').value);
  const cases = await api('/api/cases?q=' + q);
  $('caseList').innerHTML = cases.length ? cases.map(c => `
    <article class="row"><div class="row-head"><strong>${esc(c.title)}</strong>
    <span class="pill sev-${c.severity}">${c.severity}</span><span class="pill">${esc(c.status)}</span>
    <span class="pill">${esc(c.category)}</span></div>
    <p>${esc(c.description)}</p>
    <button class="btn" onclick="openCase('${c.id}')">Open workspace</button></article>`).join('')
    : '<p class="panel" style="color:var(--muted)">No cases yet.</p>';
}
async function openCase(id){
  currentCase = await api('/api/cases/' + id);
  show('workspace');
  const u = new URL(location.href); u.searchParams.set('case', id); history.replaceState({}, '', u);
  $('wsEmpty').hidden = true; $('wsBody').hidden = false;
  $('wsCaseMeta').textContent = `${currentCase.severity} · ${currentCase.category} · ${currentCase.status}`;
  $('wsCaseTitle').textContent = currentCase.title;
  $('wsCaseDesc').textContent = currentCase.description;
  const inv = currentCase.investigations && currentCase.investigations[0];
  if (inv){ currentInv = inv.id; renderInvestigation(inv); } else { renderInvestigation(null); }
}
function renderInvestigation(inv){
  $('hypList').innerHTML = inv && inv.hypotheses.length
    ? inv.hypotheses.map(h => `<div class="row"><strong>${esc(h.id)}.</strong> ${esc(h.text)}</div>`).join('')
    : '<p class="panel" style="color:var(--muted)">No hypotheses yet — run the investigation.</p>';
  $('stepList').innerHTML = inv && inv.steps.length
    ? inv.steps.map(s => `<li><b>${esc(s.node)}</b> — ${esc(s.detail)}</li>`).join('')
    : '<li>Waiting.</li>';
  $('evidenceList').innerHTML = inv && inv.evidence.length
    ? inv.evidence.map(e => `<div class="row"><div class="row-head"><span class="pill">${e.type}</span>
      <span class="pill ${e.stance==='supports'?'ok':e.stance==='contradicts'?'bad':''}">${e.stance}</span>
      <span class="kb-meta">${esc(e.source)}${e.request_id ? ' · ' + esc(e.request_id) : ''}</span></div>
      <p class="ev-code">${esc(e.content)}</p></div>`).join('')
    : '<p class="panel" style="color:var(--muted)">No evidence collected yet.</p>';
  if (inv && inv.diagnosis && inv.diagnosis.root_cause){
    $('diagnosisPanel').hidden = false;
    $('diagRoot').textContent = inv.diagnosis.root_cause;
    const pct = Math.round((inv.confidence||0)*100);
    $('diagMeta').innerHTML = `Evidence-derived confidence: <strong>${pct}%</strong><div class="confbar" role="img" aria-label="Confidence ${pct} percent"><i style="transform:scaleX(${pct/100})"></i></div>
      Status: <span class="pill">${esc(inv.status)}</span> ${inv.diagnosis.error_code ? '· error code <code>'+esc(inv.diagnosis.error_code)+'</code>' : ''}`;
    $('diagRec').textContent = (inv.recommendation||{}).action || '—';
    $('diagAlt').textContent = inv.diagnosis.alternative_explanations?.length ? 'Alternatives considered: ' + inv.diagnosis.alternative_explanations.join(' ') : '';
    $('diagUnc').textContent = inv.diagnosis.uncertainties?.length ? 'Unresolved: ' + inv.diagnosis.uncertainties.join(' ') : '';
  } else $('diagnosisPanel').hidden = true;
}
async function runInvestigation(){
  if (!currentCase) return;
  $('investigateBtn').disabled = true; $('wsProgress').hidden = false;
  $('wsProgressText').textContent = 'Classifying, testing hypotheses and collecting evidence…';
  try{
    const inv = await api(`/api/cases/${currentCase.id}/investigate`, {method:'POST'});
    currentInv = inv.id; renderInvestigation(inv);
    $('verifyResult').innerHTML = '';
  }catch(e){ $('wsProgressText').textContent = 'Investigation failed: ' + e.message; }
  $('investigateBtn').disabled = false; $('wsProgress').hidden = true;
}
function statusClass(s){
  return {verified:'ok', approved:'ok', escalated:'bad', rejected:'bad', verification_failed:'bad', awaiting_review:''}[s] ?? '';
}
async function review(action){
  if (!currentInv){ $('verifyResult').innerHTML = '<p><span class="pill bad">no investigation</span> Run the investigation first, then review it here.</p>'; return; }
  try{
    const res = await api(`/api/investigations/${currentInv}/review`, {method:'POST',
      body: JSON.stringify({action, comment: $('reviewComment').value})});
    renderInvestigation(res.investigation);
    if (res.verification){
      $('verifyResult').innerHTML = `<p><span class="pill ${res.verification.passed?'ok':'bad'}">verification ${res.verification.passed?'passed':'failed'}</span>
        Probe ${esc(res.verification.probe)} → HTTP ${res.verification.status}</p>`;
    }
    if (res.investigation.status === 'verified') $('verifyResult').innerHTML += '<p>Resolution verified and saved to the knowledge base.</p>';
  }catch(e){ $('verifyResult').innerHTML = `<p><span class="pill bad">not done</span> ${esc(e.message)}</p>`; }
}
async function loadKnowledge(){
  const q = encodeURIComponent($('kbSearch').value);
  const rows = await api('/api/knowledge?q=' + q);
  $('kbList').innerHTML = rows.length ? rows.map(a => `<article class="row"><div class="row-head">
    <strong>${esc(a.title)}</strong><span class="pill ok">${esc(a.verification_status)}</span>
    ${(a.tags||[]).map(t=>`<span class="pill">${esc(t)}</span>`).join('')}</div>
    <p><strong>Symptoms:</strong> ${esc(a.symptoms)}</p>
    <p><strong>Verified resolution:</strong> ${esc(a.verified_resolution)}</p>
    <p class="kb-meta">${(a.evidence_ids||[]).length} evidence items from source case ${esc(a.source_case_id||'—')}</p></article>`).join('')
    : '<p class="panel" style="color:var(--muted)">No verified articles yet. Verify a resolution to add one.</p>';
}
async function loadEvaluation(){
  const d = await api('/api/evaluations');
  $('evalSummary').innerHTML = d.total ? `<div class="stat"><b>${d.passed}/${d.total}</b><span>scenarios passed</span></div>` : '';
  $('evalList').innerHTML = d.runs.length ? d.runs.map(r => `<div class="row"><div class="row-head">
    <strong>${esc(r.scenario_id)}</strong><span class="pill ${r.passed?'ok':'bad'}">${r.passed?'passed':'failed'}</span>
    <span class="pill">root cause ${r.root_cause_correct?'✓':'✗'}</span><span class="pill">evidence ${r.evidence_grounded?'✓':'✗'}</span>
    <span class="pill">verification ${r.verification_ok?'✓':'✗'}</span></div>
    <p>${esc(r.details)} · ${r.duration_ms} ms</p></div>`).join('')
    : '<p class="panel" style="color:var(--muted)">No evaluation run yet.</p>';
}
async function runEvaluation(){
  $('evalBtn').disabled = true; $('evalBtn').textContent = 'Running 15 scenarios…';
  try{ await api('/api/evaluations/run', {method:'POST'}); await loadEvaluation(); }
  catch(e){ $('evalSummary').innerHTML = `<div class="stat"><span><span class="pill bad">run failed</span> ${esc(e.message)}</span></div>`; }
  $('evalBtn').disabled = false; $('evalBtn').textContent = 'Run all 15 scenarios';
}
function esc(s){ return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

$('caseForm').addEventListener('submit', async e => {
  e.preventDefault();
  const sid = $('caseScenario').value;
  const sc = sid ? (await api('/api/scenarios')).find(s => s.id === sid) : null;
  const created = await api('/api/cases', {method:'POST', body: JSON.stringify({
    title: sc ? sc.title : $('caseTitle').value,
    description: sc ? sc.symptom : $('caseDesc').value,
    severity: sc ? sc.severity : $('caseSeverity').value,
    category: sc ? sc.category : 'General',
    scenario_id: sid || null})});
  e.target.reset(); await loadCases(); openCase(created.id);
});
$('caseSearch').addEventListener('input', loadCases);
$('kbSearch').addEventListener('input', loadKnowledge);
window.addEventListener('popstate', () => {
  const u = new URL(location.href);
  const screen = u.searchParams.get('screen') || 'overview';
  show(screen, false);
  const cid = u.searchParams.get('case');
  if (cid && screen === 'workspace') openCase(cid);
});
(async () => {
  try{ const h = await api('/api/tools/health'); $('simState').textContent = 'simulated app: ' + (h.sim.body.status || 'ok'); }
  catch{ $('simState').textContent = 'simulated app: unreachable'; }
  await loadScenarios(); loadOverview();
  const u = new URL(location.href);
  const screen = u.searchParams.get('screen');
  if (screen && screen !== 'overview'){ show(screen, false); const cid = u.searchParams.get('case'); if (cid) openCase(cid); }
})();
