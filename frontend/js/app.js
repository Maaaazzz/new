let currentUser = null;
let currentCompany = null;
let activeRoleView = "technician";
let activeView = "dashboard";
let woStatusFilter = "";
let woSearchTimer = null;
let draftChecklistItems = [];
let editingCategoryId = null;
let editingChecklistId = null;
let cachedCategories = [];
let cachedChecklists = [];
let cachedIoTDevices = [];
let iotPollTimer = null;
window.__evPreviewMap = {};

function openImgModal(key) {
  const item = window.__evPreviewMap[key];
  if (!item || !item.src) return;
  document.getElementById("imgModalSrc").src = item.src;
  document.getElementById("imgModalTitle").textContent = item.title || "Evidence Preview";
  document.getElementById("imgModal").classList.remove("hidden");
}

function closeImgModal() {
  document.getElementById("imgModal").classList.add("hidden");
  document.getElementById("imgModalSrc").src = "";
}

function toast(msg, type = "ok") {
  const c = document.getElementById("toastContainer");
  const div = document.createElement("div");
  div.className = `toast ${type}`;
  div.textContent = msg;
  c.appendChild(div);
  setTimeout(() => div.remove(), 4200);
}

function statusBadge(st) {
  const s = String(st || "").toLowerCase();
  let cls = "";
  if (["approved", "completed", "pass", "online"].includes(s)) cls = "badge-ok";
  else if (["rework_required", "needs_review", "rework_recommended", "quality_review_required", "connecting"].includes(s)) cls = "badge-warn";
  else if (["rejected", "failed_verification", "evidence_missing", "error", "offline"].includes(s)) cls = "badge-err";
  return `<span class="badge ${cls}">${escHtml(s.replaceAll("_", " "))}</span>`;
}

function toggleElement(id) {
  document.getElementById(id).classList.toggle("hidden");
}

function fillDemo(email, pass) {
  document.getElementById("loginEmail").value = email;
  document.getElementById("loginPass").value = pass;
}

// Auth tabs
document.querySelectorAll(".auth-tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".auth-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const t = btn.dataset.auth;
    document.getElementById("loginForm").classList.toggle("hidden", t !== "login");
    document.getElementById("registerForm").classList.toggle("hidden", t !== "register");
    document.getElementById("forgotForm").classList.toggle("hidden", t !== "forgot");
  });
});

document.getElementById("loginForm").addEventListener("submit", async e => {
  e.preventDefault();
  try {
    const res = await api.post("/auth/login", {
      email: document.getElementById("loginEmail").value.trim(),
      password: document.getElementById("loginPass").value,
    });
    api.setTokens(res.access_token, res.refresh_token);
    await enterWorkspace();
    toast("Signed in successfully!");
  } catch (err) { toast(err.message, "err"); }
});

document.getElementById("registerForm").addEventListener("submit", async e => {
  e.preventDefault();
  try {
    const email = document.getElementById("regEmail").value.trim();
    const res = await api.post("/auth/register-company", {
      company_name: document.getElementById("regCompany").value.trim(),
      industry_focus: document.getElementById("regIndustry").value.trim(),
      contact_email: email,
      contact_phone: document.getElementById("regPhone").value.trim() || null,
      admin_full_name: document.getElementById("regAdminName").value.trim(),
      admin_email: email,
      admin_password: document.getElementById("regPass").value,
    });
    api.setTokens(res.access_token, res.refresh_token);
    await enterWorkspace();
    toast("Company workspace created!");
  } catch (err) { toast(err.message, "err"); }
});

async function handleForgotCode() {
  try {
    const res = await api.post("/auth/forgot-password", { email: document.getElementById("fpEmail").value.trim() });
    document.getElementById("fpStep2").classList.remove("hidden");
    toast(res.dev_reset_code ? `Reset code: ${res.dev_reset_code}` : res.message, "info");
  } catch (err) { toast(err.message, "err"); }
}

async function handleResetPassword() {
  try {
    await api.post("/auth/reset-password", {
      email: document.getElementById("fpEmail").value.trim(),
      reset_token: document.getElementById("fpCode").value.trim(),
      new_password: document.getElementById("fpNewPass").value,
    });
    toast("Password updated! Please sign in.");
    document.querySelector('.auth-tab[data-auth="login"]').click();
  } catch (err) { toast(err.message, "err"); }
}

async function logout() {
  try {
    if (api.refreshToken) await api.post("/auth/logout", { refresh_token: api.refreshToken });
  } catch {}
  api.setTokens("", "");
  currentUser = null;
  document.getElementById("appShell").classList.add("hidden");
  document.getElementById("authScreen").classList.remove("hidden");
}

async function enterWorkspace() {
  try {
    const [me, comp] = await Promise.all([api.get("/auth/me"), api.get("/admin/company")]);
    currentUser = me;
    currentCompany = comp;
    activeRoleView = me.role;

    document.getElementById("authScreen").classList.add("hidden");
    document.getElementById("appShell").classList.remove("hidden");
    document.getElementById("sbCompany").textContent = comp.name;
    document.getElementById("userChip").textContent = `${me.full_name} • ${me.role.toUpperCase()}`;

    const isAdmin = me.role === "admin";
    document.querySelectorAll(".admin-only").forEach(el => el.classList.toggle("hidden", !isAdmin));

    const rWrap = document.getElementById("roleSwitchWrap");
    const rSel = document.getElementById("roleViewSelect");
    if (me.role === "admin" || me.role === "supervisor") {
      rWrap.classList.remove("hidden");
      rSel.innerHTML = [
        ...(me.role === "admin" ? [`<option value="admin">Admin View</option>`] : []),
        `<option value="supervisor">Supervisor View</option>`,
        `<option value="technician">Technician View</option>`,
      ].join("");
      rSel.value = activeRoleView;
    } else {
      rWrap.classList.add("hidden");
    }

    await Promise.all([updateUnreadCount(), checkSystemHealth()]);
    await navigate("dashboard");
  } catch (err) {
    logout();
  }
}

function switchRoleView(role) {
  activeRoleView = role;
  navigate("dashboard");
}

document.querySelectorAll(".nav-item").forEach(btn => {
  btn.addEventListener("click", () => navigate(btn.dataset.view));
});

const VIEW_TITLES = {
  dashboard: ["Enterprise Quality Dashboard", "Live database KPIs, charts, and audit trail"],
  workOrders: ["Work Orders", "Assign, capture before/after photos, run AI verification & review"],
  reworks: ["Rework Management", "Track requested corrections and round-based resubmissions"],
  categories: ["Universal Work Categories", "Configure industry standards, sensors, measurements & weights"],
  checklists: ["Dynamic Checklist Builder", "Build multi-type inspection checklists for any work category"],
  iot: ["IoT & ESP32 Dashboard", "Register ESP32 / ESP32-CAM controllers & monitor sensor readings"],
  reports: ["PDF Quality Reports", "Generate and download ReportLab quality verification reports"],
  organization: ["Organization, Users & Assets", "Manage company profile, industries, departments, assets & users"],
  notifications: ["Notifications", "Task assignments, IoT out-of-range alerts & rework notices"],
  profile: ["User Profile & Settings", "Manage your profile and check live API server health"],
};

async function navigate(view) {
  if (view !== "iot" && iotPollTimer) {
    clearInterval(iotPollTimer);
    iotPollTimer = null;
  }
  activeView = view;
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  document.querySelectorAll(".view-section").forEach(s => s.classList.toggle("hidden", s.id !== `view-${view}`));
  const [t, sub] = VIEW_TITLES[view] || ["ProofOps AI", ""];
  document.getElementById("pageTitle").textContent = t;
  document.getElementById("pageSubtitle").textContent = sub;

  if (view === "dashboard") await loadDashboardView();
  else if (view === "workOrders") await loadWorkOrdersView();
  else if (view === "reworks") await loadReworksView();
  else if (view === "categories") await loadCategoriesView();
  else if (view === "checklists") await loadChecklistsView();
  else if (view === "iot") await loadIoTView();
  else if (view === "reports") await loadReportsView();
  else if (view === "organization") await loadOrganizationView();
  else if (view === "notifications") await loadNotificationsView();
  else if (view === "profile") await loadProfileView();
}

async function updateUnreadCount() {
  try {
    const unread = await api.get("/notifications?unread_only=true");
    const pill = document.getElementById("notifCountPill");
    pill.textContent = unread.length;
    pill.classList.toggle("hidden", unread.length === 0);
  } catch {}
}

// ---------- DASHBOARD ----------
async function loadDashboardView() {
  const kpiWrap = document.getElementById("dashboardKpis");
  const chartsGrid = document.getElementById("adminChartsGrid");
  const supCard = document.getElementById("supPerfCard");
  const supPendCard = document.getElementById("supPendingCard");
  const techCard = document.getElementById("techOrdersCard");
  chartsGrid.classList.add("hidden");
  supCard.classList.add("hidden");
  supPendCard.classList.add("hidden");
  techCard.classList.add("hidden");

  if (activeRoleView === "technician") {
    const wos = await api.get("/work-orders");
    const kpis = [
      ["My Work Orders", wos.length],
      ["Assigned", wos.filter(w => w.status === "assigned").length],
      ["In Progress", wos.filter(w => w.status === "in_progress").length],
      ["Rework Required", wos.filter(w => w.status === "rework_required").length],
      ["Approved / Done", wos.filter(w => ["approved", "completed"].includes(w.status)).length],
    ];
    kpiWrap.innerHTML = kpis.map(([l, v]) => `<div class="kpi-card"><div class="kpi-val">${v}</div><div class="kpi-lbl">${l}</div></div>`).join("");
    techCard.classList.remove("hidden");
    document.getElementById("techOrdersTable").innerHTML = wos.length
      ? `<table><tr><th>Code</th><th>Title</th><th>Category</th><th>Status</th><th>Action</th></tr>` +
        wos.map(w => `<tr><td><b>${escHtml(w.work_order_code)}</b></td><td>${escHtml(w.title)}</td><td>${escHtml(w.work_category_name || "")}</td><td>${statusBadge(w.status)}</td><td><button class="btn btn-teal btn-sm" onclick="navigate('workOrders').then(()=>openWorkOrder(${w.id}))">Open Task</button></td></tr>`).join("") + `</table>`
      : `<div class="muted small">No work orders assigned yet.</div>`;
  } else if (activeRoleView === "supervisor") {
    const [wos, perf] = await Promise.all([api.get("/work-orders"), api.get("/quality/technician-performance")]);
    const pending = wos.filter(w => w.status === "quality_review_required");
    const kpis = [
      ["Total Work Orders", wos.length],
      ["Pending Review", pending.length],
      ["Rework Required", wos.filter(w => w.status === "rework_required").length],
      ["Approved / Done", wos.filter(w => ["approved", "completed"].includes(w.status)).length],
    ];
    kpiWrap.innerHTML = kpis.map(([l, v]) => `<div class="kpi-card"><div class="kpi-val">${v}</div><div class="kpi-lbl">${l}</div></div>`).join("");
    supPendCard.classList.remove("hidden");
    document.getElementById("supPendingTable").innerHTML = pending.length
      ? `<table><tr><th>Code</th><th>Title</th><th>Technician</th><th>Round</th><th>Action</th></tr>` +
        pending.map(w => `<tr><td><b>${escHtml(w.work_order_code)}</b></td><td>${escHtml(w.title)}</td><td>${escHtml(w.assigned_technician_name || "Unassigned")}</td><td>R${w.current_round}</td><td><button class="btn btn-teal btn-sm" onclick="navigate('workOrders').then(()=>openWorkOrder(${w.id}))">Review</button></td></tr>`).join("") + `</table>`
      : `<div class="muted small">No work orders currently waiting for supervisor review.</div>`;
    supCard.classList.remove("hidden");
    document.getElementById("supTechPerfTable").innerHTML = perf.length
      ? `<table><tr><th>Technician</th><th>Assigned</th><th>Completed</th><th>Rework</th><th>Avg Score</th></tr>` +
        perf.map(p => `<tr><td><b>${escHtml(p.full_name)}</b><br/><span class="muted small">${escHtml(p.email)}</span></td><td>${p.total_assigned}</td><td>${p.completed_or_approved}</td><td>${p.rework_count}</td><td><b>${p.avg_quality_score ?? "N/A"}%</b></td></tr>`).join("") + `</table>`
      : "No technicians registered.";
  } else {
    const d = await api.get("/admin/dashboard");
    const k = d.kpis;
    const items = [
      ["Total Work Orders", k.total_work_orders],
      ["Assigned", k.assigned_work],
      ["In Progress", k.in_progress],
      ["Pending AI Check", k.pending_ai_verification],
      ["Pending Review", k.pending_supervisor_review],
      ["Approved / Done", k.approved_work],
      ["Rejected", k.rejected_work],
      ["Rework Required", k.rework_required],
      ["Active IoT Devices", k.active_iot_devices],
      ["Offline IoT Devices", k.offline_iot_devices],
      ["Avg Quality Score", k.average_quality_score !== null ? `${k.average_quality_score}%` : "N/A"],
    ];
    kpiWrap.innerHTML = items.map(([l, v]) => `<div class="kpi-card"><div class="kpi-val">${escHtml(v)}</div><div class="kpi-lbl">${escHtml(l)}</div></div>`).join("");
    chartsGrid.classList.remove("hidden");
    renderBarChartSvg("chartCompletion", d.charts.work_completion);
    renderScoreDonut("chartScoreDist", d.charts.quality_score_distribution);
    renderPerfList("chartDeptPerf", d.charts.department_performance, "department");
    renderPerfList("chartCatPerf", d.charts.work_category_performance, "category");
    renderTrendSvg("chartMonthly", d.charts.monthly_verification_trends, "#0D9488");
    renderTrendSvg("chartRework", d.charts.rework_trends, "#D97706");
  }

  const logs = await api.get("/audit?limit=15");
  document.getElementById("dashboardAudit").innerHTML = logs.length
    ? `<table><tr><th>Timestamp</th><th>Action</th><th>Entity</th><th>Details</th></tr>` +
      logs.map(l => `<tr><td class="small">${escHtml(l.created_at)}</td><td><span class="badge badge-navy">${escHtml(l.action)}</span></td><td>${escHtml(l.entity_type)} #${l.entity_id ?? "-"}</td><td class="small muted">${escHtml(JSON.stringify(l.details))}</td></tr>`).join("") + `</table>`
    : `<div class="muted small">No audit events recorded yet.</div>`;
}

// ---------- WORK ORDERS ----------
async function loadWorkOrdersView() {
  const canCreate = currentUser.role !== "technician";
  document.getElementById("createWoCard").classList.toggle("hidden", !canCreate);
  if (canCreate) {
    const [cats, depts, assets, users] = await Promise.all([
      api.get("/categories"), api.get("/admin/departments"), api.get("/assets"), api.get("/admin/users"),
    ]);
    document.getElementById("woCategory").innerHTML = cats.map(c => `<option value="${c.id}">${escHtml(c.name)} (${escHtml(c.industry)})</option>`).join("");
    document.getElementById("woDept").innerHTML = `<option value="">Inherit / None</option>` + depts.map(d => `<option value="${d.id}">${escHtml(d.name)}</option>`).join("");
    document.getElementById("woAsset").innerHTML = `<option value="">None</option>` + assets.map(a => `<option value="${a.id}">${escHtml(a.asset_code)} - ${escHtml(a.name)}</option>`).join("");
    document.getElementById("woTech").innerHTML = `<option value="">Unassigned</option>` + users.filter(u => u.role === "technician").map(u => `<option value="${u.id}">${escHtml(u.full_name)}</option>`).join("");
    document.getElementById("woSup").innerHTML = `<option value="">Any Supervisor</option>` + users.filter(u => u.role === "supervisor" || u.role === "admin").map(u => `<option value="${u.id}">${escHtml(u.full_name)}</option>`).join("");
  }

  const statuses = ["", "created", "assigned", "in_progress", "evidence_submitted", "ai_verification_processing", "quality_review_required", "approved", "rejected", "rework_required", "completed"];
  document.getElementById("woStatusFilters").innerHTML = statuses.map(s =>
    `<button class="pill-btn ${woStatusFilter === s ? "active" : ""}" onclick="setWoFilter('${s}')">${s ? s.replaceAll("_", " ").toUpperCase() : "ALL"}</button>`
  ).join("");

  const queryParts = [];
  if (woStatusFilter) queryParts.push(`status_filter=${encodeURIComponent(woStatusFilter)}`);
  const priEl = document.getElementById("woPriorityFilter");
  if (priEl && priEl.value) queryParts.push(`priority=${encodeURIComponent(priEl.value)}`);
  const srchEl = document.getElementById("woSearchInput");
  if (srchEl && srchEl.value.trim()) queryParts.push(`search=${encodeURIComponent(srchEl.value.trim())}`);
  const query = queryParts.length ? `?${queryParts.join("&")}` : "";
  const wos = await api.get(`/work-orders${query}`);
  document.getElementById("woTableWrap").innerHTML = wos.length
    ? `<table><tr><th>Code</th><th>Title</th><th>Category &amp; Industry</th><th>Technician</th><th>Priority</th><th>Status</th><th>Action</th></tr>` +
      wos.map(w => `<tr>
        <td><b>${escHtml(w.work_order_code)}</b></td>
        <td><b>${escHtml(w.title)}</b></td>
        <td>${escHtml(w.work_category_name || "")}<br/><span class="muted small">${escHtml(w.industry || "")}</span></td>
        <td>${escHtml(w.assigned_technician_name || "Unassigned")}</td>
        <td>${escHtml((w.priority || "").toUpperCase())}</td>
        <td>${statusBadge(w.status)}</td>
        <td><button class="btn btn-navy btn-sm" onclick="openWorkOrder(${w.id})">Open</button></td>
      </tr>`).join("") + `</table>`
    : `<div class="muted small">No work orders found.</div>`;
}

function setWoFilter(st) {
  woStatusFilter = st;
  loadWorkOrdersView();
}

function debouncedWoSearch() {
  clearTimeout(woSearchTimer);
  woSearchTimer = setTimeout(() => loadWorkOrdersView(), 280);
}

async function createWorkOrder(e) {
  e.preventDefault();
  try {
    const startVal = document.getElementById("woStart").value;
    const dueVal = document.getElementById("woDue").value;
    await api.post("/work-orders", {
      work_category_id: Number(document.getElementById("woCategory").value),
      department_id: document.getElementById("woDept").value ? Number(document.getElementById("woDept").value) : null,
      asset_id: document.getElementById("woAsset").value ? Number(document.getElementById("woAsset").value) : null,
      title: document.getElementById("woTitle").value.trim(),
      description: document.getElementById("woDesc").value.trim() || null,
      priority: document.getElementById("woPriority").value,
      start_date: startVal ? `${startVal}T09:00:00` : null,
      due_date: dueVal ? `${dueVal}T17:00:00` : null,
      assigned_technician_id: document.getElementById("woTech").value ? Number(document.getElementById("woTech").value) : null,
      assigned_supervisor_id: document.getElementById("woSup").value ? Number(document.getElementById("woSup").value) : null,
    });
    e.target.reset();
    document.getElementById("createWoFormWrap").classList.add("hidden");
    toast("Work order created!");
    await loadWorkOrdersView();
  } catch (err) { toast(err.message, "err"); }
}

async function openWorkOrder(id) {
  const [wo, chk] = await Promise.all([api.get(`/work-orders/${id}`), api.get(`/checklists/work-orders/${id}`)]);
  const wrap = document.getElementById("woDetailWrap");
  wrap.classList.remove("hidden");

  const qs = wo.latest_quality_score;
  const allItems = (chk.checklists || []).flatMap(c => c.items || []);
  const detailMap = {};
  (chk.evaluation?.items_detail || []).forEach(d => detailMap[d.checklist_item_id] = d);
  const prevMap = chk.previous_responses || {};

  const chkHtml = allItems.length ? allItems.map(it => {
    const d = detailMap[it.id] || {};
    const pr = prevMap[String(it.id)] || {};
    const val = d.response_value ?? d.numeric_value ?? pr.response_value ?? pr.numeric_value ?? "";
    let inputHtml = `<input id="wo_chk_${it.id}" value="${escHtml(val)}" placeholder="Enter ${escHtml(it.item_type)}" />`;
    if (it.item_type === "yes_no") {
      inputHtml = `<select id="wo_chk_${it.id}"><option value="">-- Select --</option><option value="yes" ${val==="yes"?"selected":""}>Yes</option><option value="no" ${val==="no"?"selected":""}>No</option></select>`;
    } else if (it.item_type === "pass_fail") {
      inputHtml = `<select id="wo_chk_${it.id}"><option value="">-- Select --</option><option value="pass" ${val==="pass"?"selected":""}>Pass</option><option value="fail" ${val==="fail"?"selected":""}>Fail</option></select>`;
    } else if (it.item_type === "dropdown") {
      inputHtml = `<select id="wo_chk_${it.id}"><option value="">-- Select --</option>${(it.options||[]).map(o => `<option value="${escHtml(o)}" ${val===o?"selected":""}>${escHtml(o)}</option>`).join("")}</select>`;
    } else if (it.item_type === "datetime") {
      inputHtml = `<input id="wo_chk_${it.id}" type="datetime-local" value="${escHtml(val.replace(" ", "T"))}" />`;
    } else if (it.item_type === "numeric") {
      inputHtml = `<input id="wo_chk_${it.id}" type="number" step="any" value="${escHtml(val)}" placeholder="Enter ${escHtml(it.unit || 'value')}" />`;
    }
    const badge = d.is_passed === true ? `<span class="badge badge-ok">PASS</span>` : (d.is_passed === false ? `<span class="badge badge-err">FAIL</span>` : "");
    return `<div class="subcard"><div style="display:flex;justify-content:space-between;"><b>${escHtml(it.item_name)}${it.is_required ? " *" : ""}</b>${badge}</div><div class="muted small">${escHtml(d.validation_message || it.expected_result || "")}</div>${inputHtml}</div>`;
  }).join("") + `<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;"><button class="btn btn-teal btn-sm" onclick="submitWoChecklist(${id}, ${escHtml(JSON.stringify(allItems.map(i => ({id:i.id, type:i.item_type}))))})">Save &amp; Validate Checklist</button><button class="btn btn-ghost btn-sm" onclick="saveOfflineWoDraft(${id})">Save Offline Draft</button>${localStorage.getItem(`poa_offline_draft_${id}`) ? `<button class="btn btn-navy btn-sm" onclick="restoreOfflineWoDraft(${id})">Restore Draft</button>` : ""}</div>`
  : `<div class="muted small">No checklist configured for this category.</div>`;

  const reqMeas = wo.measurement_requirements || [];
  const latestMeas = {};
  (wo.measurements || []).forEach(m => { if (!latestMeas[m.measurement_key]) latestMeas[m.measurement_key] = m; });
  const measHtml = reqMeas.length ? reqMeas.map(m => {
    const cur = latestMeas[m.key];
    return `<div class="subcard"><label>${escHtml(m.label)} (${escHtml(m.unit)}) [${m.min_value ?? "-inf"} .. ${m.max_value ?? "+inf"}]</label><input type="number" step="any" id="wo_meas_${escHtml(m.key)}" value="${cur ? cur.measured_value : ""}" /></div>`;
  }).join("") + `<button class="btn btn-navy btn-sm" style="margin-top:8px;" onclick="submitWoMeasurements(${id}, ${escHtml(JSON.stringify(reqMeas))})">Save Measurements</button>`
  : `<div class="muted small">No standalone measurements configured.</div>`;

  const scoreHtml = qs ? `
    <div style="background:var(--navy);color:#fff;padding:16px;border-radius:12px;margin-bottom:12px;">
      <div style="font-size:28px;font-weight:800;">${qs.overall_score !== null ? qs.overall_score + " / 100" : "N/A"}</div>
      <div style="color:var(--teal-light);font-weight:700;">${escHtml(qs.status_label)}</div>
      <div class="small" style="color:#CBD5E1;margin-top:4px;">${escHtml(qs.final_reason)}</div>
    </div>
    ${qs.mandatory_override_triggered ? `<div class="alert-box alert-err" style="margin-bottom:10px;">Mandatory Override Triggered: ${escHtml(qs.override_reason)}</div>` : ""}
    ${[
      ["Image Evidence Quality", qs.image_evidence_score],
      ["Checklist Completion", qs.checklist_score],
      ["Visual Quality Verification", qs.visual_quality_score],
      ["Measurement Compliance", qs.measurement_compliance_score],
      ["Instruction Compliance", qs.instruction_compliance_score],
      ["Evidence Completeness", qs.evidence_completeness_score],
    ].map(([lbl, val]) => `<div class="progress-row"><div class="progress-head"><span>${lbl}</span><span>${val !== null && val !== undefined ? val + "%" : "N/A"}</span></div><div class="progress-track"><div class="progress-fill" style="width:${val || 0}%;"></div></div></div>`).join("")}
    ${(qs.failed_criteria || []).length ? `<div class="subcard" style="border-left:3px solid var(--danger);"><b>Failed Criteria</b><ul class="simple-list">${qs.failed_criteria.map(f => `<li>${escHtml(f)}</li>`).join("")}</ul></div>` : ""}
    ${(qs.missing_evidence || []).length ? `<div class="subcard" style="border-left:3px solid var(--warn);"><b>Missing Evidence</b><ul class="simple-list">${qs.missing_evidence.map(m => `<li>${escHtml(m)}</li>`).join("")}</ul></div>` : ""}
    ${(qs.ai_findings || []).length ? `<div class="subcard"><b>Quality Engine AI Findings</b><ul class="simple-list">${qs.ai_findings.map(a => `<li>${escHtml(a)}</li>`).join("")}</ul></div>` : ""}
    ${(qs.measurement_findings || []).length ? `<div class="subcard"><b>Measurement &amp; IoT Findings</b><ul class="simple-list">${qs.measurement_findings.map(mf => `<li>${escHtml(mf)}</li>`).join("")}</ul></div>` : ""}
  ` : `<div class="muted small">Run AI Verification &amp; Scoring to compute score.</div>`;

  const aiHtml = (wo.ai_verification_results || []).map(r => `
    <div class="subcard">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>Evidence #${r.evidence_file_id ?? "Summary"}</strong>
        ${statusBadge(r.verification_status)}
      </div>
      <div class="inline-actions" style="margin:6px 0;flex-wrap:wrap;">
        ${r.is_simulated_vision ? `<span class="badge badge-warn">Local OpenCV Heuristic Mode</span>` : `<span class="badge badge-navy">${escHtml(r.analysis_mode || "vision")}</span>`}
        ${r.is_duplicate ? `<span class="badge badge-err">Duplicate of File #${r.duplicate_of_file_id || "?"}</span>` : ""}
        ${r.confidence !== null && r.confidence !== undefined ? `<span class="badge">Confidence: ${Math.round(Number(r.confidence) * 100)}%</span>` : ""}
      </div>
      <div class="small">Clarity: <b>${r.clarity_score}/100</b> • Relevance: <b>${r.relevance_score ?? "N/A"}%</b>${r.before_after_diff_score !== null ? ` • Before/After Diff: <b>${r.before_after_diff_score}%</b>` : ""}</div>
      <ul class="simple-list">${(r.visual_observations || []).map(o => `<li>${escHtml(o)}</li>`).join("")}</ul>
      ${(r.verification_reasons || []).length ? `<div class="small muted" style="margin-top:4px;"><b>Reasons:</b> ${escHtml(r.verification_reasons.join("; "))}</div>` : ""}
      ${(r.potential_defects || []).length ? `<div class="small" style="color:var(--danger);margin-top:4px;"><b>Flags:</b> ${escHtml(r.potential_defects.join("; "))}</div>` : ""}
      <div class="small" style="margin-top:4px;"><b>Recommended Action:</b> ${escHtml(r.recommended_action)}</div>
    </div>
  `).join("");

  const canReview = currentUser.role === "admin" || currentUser.role === "supervisor";
  let assignUsersHtml = "";
  let companyIotDevs = [];
  try { companyIotDevs = await api.get("/iot/devices"); } catch {}
  if (canReview) {
    try {
      const users = await api.get("/admin/users");
      const techs = users.filter(u => u.role === "technician");
      const sups = users.filter(u => u.role === "supervisor" || u.role === "admin");
      assignUsersHtml = `
        <div class="subcard" style="margin-bottom:12px;">
          <div class="grid-3" style="align-items:end;">
            <div><label>Technician</label><select id="woReassignTech" style="margin:0;"><option value="">Unassigned</option>${techs.map(t => `<option value="${t.id}" ${wo.assigned_technician_id === t.id ? "selected" : ""}>${escHtml(t.full_name)}</option>`).join("")}</select></div>
            <div><label>Supervisor</label><select id="woReassignSup" style="margin:0;"><option value="">Any Supervisor</option>${sups.map(s => `<option value="${s.id}" ${wo.assigned_supervisor_id === s.id ? "selected" : ""}>${escHtml(s.full_name)}</option>`).join("")}</select></div>
            <div><button class="btn btn-navy btn-sm" onclick="reassignWorkOrder(${id})">Update Assignment</button></div>
          </div>
        </div>`;
    } catch {}
  }

  const linkedDevs = companyIotDevs.filter(d => d.assigned_work_order_id === wo.id);
  const woIotControls = companyIotDevs.length ? `
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap;">
      <select id="woLinkIoTDev" style="width:210px;margin:0;">${companyIotDevs.map(d => `<option value="${d.id}" ${d.assigned_work_order_id === wo.id ? "selected" : ""}>${escHtml(d.device_uid)} (${escHtml(d.device_name)})</option>`).join("")}</select>
      <button class="btn btn-ghost btn-sm" onclick="linkWorkOrderIoT(${id}, false)">Link Device</button>
      <button class="btn btn-navy btn-sm" onclick="linkWorkOrderIoT(${id}, true)">Simulate Reading</button>
    </div>` : "";

  const reviewsHtml = (wo.supervisor_reviews || []).length ? `
    <div class="subcard" style="margin-top:16px;">
      <h4>Supervisor Review History (${wo.supervisor_reviews.length})</h4>
      <table><tr><th>Time</th><th>Decision</th><th>Score</th><th>Comments / Reason</th></tr>
      ${wo.supervisor_reviews.map(rv => `<tr><td class="small">${escHtml(rv.reviewed_at)}</td><td>${statusBadge(rv.decision)}</td><td>${rv.quality_score_snapshot ?? "N/A"}%</td><td class="small">${escHtml(rv.comments || rv.rework_instructions || rv.rejection_reason || "-")}</td></tr>`).join("")}
      </table>
    </div>` : "";

  wrap.innerHTML = `
    <div class="card">
      <div class="card-head">
        <div>
          <h3>${escHtml(wo.work_order_code)}: ${escHtml(wo.title)} ${statusBadge(wo.status)}</h3>
          <div class="muted small">${escHtml(wo.work_category_name)} (${escHtml(wo.industry)}) • Dept: ${escHtml(wo.department_name || "General")} • Asset: ${escHtml(wo.asset_code ? `${wo.asset_code} (${wo.asset_name || ""})` : "None")} • Priority: ${escHtml((wo.priority || "medium").toUpperCase())} • Round ${wo.current_round}</div>
          <div class="muted small">Technician: ${escHtml(wo.assigned_technician_name || "Unassigned")} • Supervisor: ${escHtml(wo.assigned_supervisor_name || "Unassigned")}${wo.start_date || wo.due_date ? ` • Start: ${escHtml(wo.start_date || "-")} • Due: ${escHtml(wo.due_date || "-")}` : ""}</div>
        </div>
        <div class="inline-actions" style="flex-wrap:wrap;">
          ${wo.status === "assigned" || wo.status === "created" ? `<button class="btn btn-navy btn-sm" onclick="startWorkOrder(${id})">Start Task</button>` : ""}
          <button class="btn btn-ghost btn-sm" onclick="runEvidenceVerifyOnly(${id})">Check Evidence AI</button>
          <button class="btn btn-teal btn-sm" onclick="submitForVerification(${id})">Run AI Verification &amp; Score</button>
          <button class="btn btn-ghost btn-sm" onclick="generatePdfForWo(${id})">Generate PDF</button>
        </div>
      </div>

      ${assignUsersHtml}
      ${wo.status === "rework_required" ? `<div class="alert-box alert-warn" style="margin-bottom:8px;"><b>Rework Active (Round ${wo.current_round}):</b> Prior round photos are preserved in history. Upload new after/rework evidence, update checklist/measurements, and click <b>Run AI Verification &amp; Score</b>.</div>` : ""}
      ${(wo.rework_requests || []).length ? `<div class="alert-box alert-warn" style="margin-bottom:10px;">${wo.rework_requests.map(rw => `Round ${rw.round_number} [${escHtml(rw.status)}]: ${escHtml(rw.required_corrections)}`).join("<br/>")}</div>` : ""}
      ${wo.description ? `<p class="small"><b>Scope / Description:</b> ${escHtml(wo.description)}</p>` : ""}
      <p><b>Work Instructions:</b> ${escHtml(wo.work_instructions || "Follow category standards.")}</p>

      <div class="grid-2">
        <div>
          <h4>1. Upload Before / During / After Photos</h4>
          <div class="grid-2">
            <div><select id="woEvType"><option value="before">Before Work</option><option value="after">After Work</option><option value="during">During Work</option><option value="iot_snapshot">IoT Snapshot</option></select></div>
            <div><input id="woEvCaption" placeholder="Caption (optional)" /></div>
          </div>
          <input id="woEvFile" type="file" accept="image/*" capture="environment" />
          <button class="btn btn-teal btn-sm" onclick="uploadWoPhoto(${id})">Upload Photo Evidence</button>
          <div id="woBeforeAfter_${id}" class="hidden" style="margin-top:10px;"></div>
          <div id="woGallery_${id}" class="ev-gallery"></div>

          <h4 style="margin-top:16px;">2. Dynamic Checklist</h4>
          ${chkHtml}

          <h4 style="margin-top:16px;">3. Technical Measurements</h4>
          ${measHtml}
        </div>

        <div>
          <h4>4. Quality Score Assessment</h4>
          ${scoreHtml}

          <h4 style="margin-top:16px;">5. AI Verification Observations</h4>
          ${aiHtml || `<div class="muted small">No AI verification run yet.</div>`}

          <h4 style="margin-top:16px;">6. IoT Readings Linked (${(wo.iot_readings || []).length}${linkedDevs.length ? ` • ${linkedDevs.length} device(s)` : ""})</h4>
          ${woIotControls}
          ${(wo.iot_readings || []).length ? `<table><tr><th>Sensor</th><th>Value</th><th>Status</th></tr>${wo.iot_readings.slice(0, 8).map(r => `<tr><td>${escHtml(r.sensor_key)}</td><td>${r.sensor_value} ${escHtml(r.unit)}${r.is_simulated ? " [SIM]" : ""}</td><td>${statusBadge(r.is_out_of_range ? "error" : "pass")}</td></tr>`).join("")}</table>` : `<div class="muted small">No IoT readings linked to this work order.</div>`}

          ${canReview ? `
            <div class="subcard" style="margin-top:16px;">
              <h4>7. Supervisor Final Decision</h4>
              <input id="woRevComments" placeholder="Supervisor review comments" />
              <input id="woRevReason" placeholder="Rejection reason or Rework corrections (required for Reject/Rework)" />
              <div class="inline-actions">
                <button class="btn btn-ok btn-sm" onclick="submitSupervisorDecision(${id}, 'approved')">Approve &amp; Complete</button>
                <button class="btn btn-warn btn-sm" onclick="submitSupervisorDecision(${id}, 'rework_required')">Request Rework</button>
                <button class="btn btn-danger btn-sm" onclick="submitSupervisorDecision(${id}, 'rejected')">Reject</button>
              </div>
            </div>` : ""}
          ${reviewsHtml}
        </div>
      </div>

      ${(wo.audit_logs || []).length ? `
        <div class="subcard" style="margin-top:16px;">
          <h4>Work Order Audit Trail (${wo.audit_logs.length})</h4>
          <table><tr><th>Time</th><th>Action</th><th>Details</th></tr>
          ${wo.audit_logs.slice(0, 12).map(al => `<tr><td class="small">${escHtml(al.created_at)}</td><td><span class="badge badge-navy">${escHtml(al.action)}</span></td><td class="small muted">${escHtml(JSON.stringify(al.details))}</td></tr>`).join("")}
          </table>
        </div>` : ""}
    </div>
  `;
  loadWoThumbnails(id, wo.evidence_files || []);
  wrap.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function loadWoThumbnails(woId, files) {
  const el = document.getElementById(`woGallery_${woId}`);
  const cmpEl = document.getElementById(`woBeforeAfter_${woId}`);
  if (!el) return;
  if (!files.length) {
    el.innerHTML = `<div class="muted small">No evidence photos uploaded yet.</div>`;
    return;
  }
  const urlCache = {};
  const cards = await Promise.all(files.map(async ef => {
    let src = "";
    try {
      src = await api.fetchBlobUrl(ef.download_url);
      urlCache[ef.id] = src;
    } catch {}
    const title = `${ef.evidence_type.toUpperCase()} (Round ${ef.submission_round}) - ${ef.caption || ef.file_name}`;
    const key = `ev_${woId}_${ef.id}`;
    if (src) window.__evPreviewMap[key] = { src, title };
    return `<div class="ev-card">${src ? `<img src="${src}" alt="Evidence" onclick="openImgModal('${key}')"/>` : `<div style="height:130px;background:#E2E8F0;"></div>`}<div class="ev-meta"><b>${escHtml(ef.evidence_type.toUpperCase())}</b> (R${ef.submission_round})${ef.is_archived ? ` <span class="badge">Archived</span>` : ""}<br/><span class="muted">${escHtml(ef.caption || ef.file_name)}</span></div></div>`;
  }));
  el.innerHTML = cards.join("");

  const beforeEv = files.filter(f => f.evidence_type === "before" && !f.is_archived).pop();
  const afterEv = files.filter(f => f.evidence_type === "after" && !f.is_archived)[0];
  if (cmpEl && beforeEv && afterEv && urlCache[beforeEv.id] && urlCache[afterEv.id]) {
    cmpEl.classList.remove("hidden");
    const bKey = `ev_${woId}_${beforeEv.id}`;
    const aKey = `ev_${woId}_${afterEv.id}`;
    cmpEl.innerHTML = `
      <div class="subcard">
        <div class="small" style="font-weight:700;margin-bottom:6px;color:var(--navy);">Before vs After Visual Comparison (Click to zoom)</div>
        <div class="grid-2">
          <div><img src="${urlCache[beforeEv.id]}" class="zoomable-img" onclick="openImgModal('${bKey}')" style="width:100%;height:140px;object-fit:cover;border-radius:8px;"/><div class="small muted">BEFORE (R${beforeEv.submission_round})</div></div>
          <div><img src="${urlCache[afterEv.id]}" class="zoomable-img" onclick="openImgModal('${aKey}')" style="width:100%;height:140px;object-fit:cover;border-radius:8px;"/><div class="small muted">AFTER (R${afterEv.submission_round})</div></div>
        </div>
      </div>`;
  }
}

async function startWorkOrder(id) {
  try {
    await api.post(`/work-orders/${id}/status`, { status: "in_progress" });
    toast("Work order started!");
    await Promise.all([loadWorkOrdersView(), openWorkOrder(id)]);
  } catch (err) { toast(err.message, "err"); }
}

async function reassignWorkOrder(id) {
  try {
    const tVal = document.getElementById("woReassignTech")?.value;
    const sVal = document.getElementById("woReassignSup")?.value;
    await api.post(`/work-orders/${id}/assign`, {
      technician_id: tVal ? Number(tVal) : null,
      supervisor_id: sVal ? Number(sVal) : null,
    });
    toast("Work order assignment updated!");
    await Promise.all([loadWorkOrdersView(), openWorkOrder(id)]);
  } catch (err) { toast(err.message, "err"); }
}

async function uploadWoPhoto(woId) {
  const f = document.getElementById("woEvFile").files[0];
  if (!f) return toast("Select an image file first.", "err");
  const fd = new FormData();
  fd.append("evidence_type", document.getElementById("woEvType").value);
  fd.append("caption", document.getElementById("woEvCaption").value.trim());
  fd.append("file", f);
  try {
    await api.post(`/evidence/work-orders/${woId}/upload`, fd);
    toast("Photo evidence uploaded!");
    await openWorkOrder(woId);
  } catch (err) { toast(err.message, "err"); }
}

async function submitWoChecklist(woId, items) {
  try {
    const responses = items.map(it => {
      const raw = (document.getElementById(`wo_chk_${it.id}`)?.value || "").trim();
      return it.type === "numeric"
        ? { checklist_item_id: it.id, response_value: raw, numeric_value: raw !== "" ? Number(raw) : null }
        : { checklist_item_id: it.id, response_value: raw.replace("T", " ") };
    });
    const res = await api.post(`/checklists/work-orders/${woId}/submit`, { responses });
    localStorage.removeItem(`poa_offline_draft_${woId}`);
    toast(`Checklist validated! Score: ${res.checklist_score ?? "N/A"}%`);
    await openWorkOrder(woId);
  } catch (err) { toast(err.message, "err"); }
}

function saveOfflineWoDraft(woId) {
  const inputs = {};
  document.querySelectorAll(`[id^="wo_chk_"]`).forEach(el => { inputs[el.id] = el.value; });
  localStorage.setItem(`poa_offline_draft_${woId}`, JSON.stringify(inputs));
  toast("Checklist draft saved locally in browser storage.", "info");
}

function restoreOfflineWoDraft(woId) {
  const raw = localStorage.getItem(`poa_offline_draft_${woId}`);
  if (!raw) return toast("No local draft found.", "info");
  const inputs = JSON.parse(raw);
  Object.entries(inputs).forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.value = val;
  });
  toast("Offline draft restored into form!", "info");
}

async function submitWoMeasurements(woId, reqs) {
  try {
    const measurements = [];
    for (const r of reqs) {
      const val = document.getElementById(`wo_meas_${r.key}`)?.value;
      if (val !== undefined && val !== "") {
        measurements.push({ measurement_key: r.key, label: r.label, unit: r.unit, measured_value: Number(val) });
      }
    }
    if (!measurements.length) return toast("Enter at least one measurement value.", "err");
    await api.post(`/work-orders/${woId}/measurements`, { measurements });
    toast("Technical measurements saved!");
    await openWorkOrder(woId);
  } catch (err) { toast(err.message, "err"); }
}

async function runEvidenceVerifyOnly(woId) {
  try {
    const res = await api.post(`/evidence/work-orders/${woId}/verify`);
    const list = Array.isArray(res) ? res : [];
    const statuses = [...new Set(list.map(r => r.verification_status))].join(", ") || "completed";
    toast(`AI Evidence Check complete (${list.length} result(s): ${statuses})`);
    await openWorkOrder(woId);
  } catch (err) { toast(err.message, "err"); }
}

async function linkWorkOrderIoT(woId, alsoSimulate) {
  const devEl = document.getElementById("woLinkIoTDev");
  if (!devEl || !devEl.value) return;
  const devId = Number(devEl.value);
  try {
    await api.post(`/iot/devices/${devId}/connect`, { work_order_id: woId, connection_status: "online" });
    if (alsoSimulate) {
      const sim = await api.post(`/iot/devices/${devId}/simulate-reading`, { work_order_id: woId });
      toast(`[SIMULATED] Linked device & sent ${sim.ingested_count} reading(s) to WO #${woId}.`);
    } else {
      toast("IoT device linked to work order!");
    }
    await openWorkOrder(woId);
  } catch (err) { toast(err.message, "err"); }
}

async function submitForVerification(woId) {
  try {
    const res = await api.post(`/work-orders/${woId}/submit-for-verification`);
    toast(`AI Verification complete! Score: ${res.quality_score ?? "N/A"} (${res.status_label})`);
    await Promise.all([loadWorkOrdersView(), openWorkOrder(woId), updateUnreadCount()]);
  } catch (err) { toast(err.message, "err"); }
}

async function submitSupervisorDecision(woId, decision) {
  const comments = document.getElementById("woRevComments").value.trim();
  const reason = document.getElementById("woRevReason").value.trim();
  try {
    await api.post(`/quality/work-orders/${woId}/review`, {
      decision,
      comments: comments || null,
      rejection_reason: decision === "rejected" ? reason : null,
      rework_instructions: decision === "rework_required" ? (reason || comments) : null,
      mark_completed: true,
    });
    toast(`Supervisor decision recorded: ${decision.toUpperCase()}`);
    await Promise.all([loadWorkOrdersView(), openWorkOrder(woId), updateUnreadCount()]);
  } catch (err) { toast(err.message, "err"); }
}

async function generatePdfForWo(woId) {
  try {
    const res = await api.post(`/reports/work-orders/${woId}/generate`);
    toast(`Generated PDF ${res.report_code}`);
    await downloadPdfFile(res.download_url, `${res.report_code}.pdf`);
  } catch (err) { toast(err.message, "err"); }
}

// ---------- REWORKS ----------
async function loadReworksView() {
  const rows = await api.get("/quality/reworks");
  document.getElementById("reworksListWrap").innerHTML = rows.length
    ? `<table><tr><th>Work Order</th><th>Round</th><th>Required Corrections</th><th>Status</th><th>Requested At</th><th>Action</th></tr>` +
      rows.map(r => `<tr><td>#${r.work_order_id}</td><td>Round ${r.round_number}</td><td>${escHtml(r.required_corrections)}</td><td>${statusBadge(r.status)}</td><td class="small">${escHtml(r.requested_at)}</td><td><button class="btn btn-navy btn-sm" onclick="navigate('workOrders').then(()=>openWorkOrder(${r.work_order_id}))">Open WO</button></td></tr>`).join("") + `</table>`
    : `<div class="muted small">No rework requests found.</div>`;
}

// ---------- CATEGORIES ----------
async function loadCategoriesView() {
  const isAdmin = currentUser.role === "admin";
  document.getElementById("categoryBuilderCard").classList.toggle("hidden", !isAdmin);
  const [cats, inds, depts] = await Promise.all([
    api.get("/categories"), api.get("/admin/industries"), api.get("/admin/departments"),
  ]);
  cachedCategories = cats;
  if (isAdmin) {
    document.getElementById("catIndustry").innerHTML = inds.map(i => `<option value="${escHtml(i.name)}">${escHtml(i.name)}</option>`).join("");
    document.getElementById("catDept").innerHTML = `<option value="">Any / Unassigned</option>` + depts.map(d => `<option value="${d.id}">${escHtml(d.name)}</option>`).join("");
  }
  document.getElementById("categoriesListWrap").innerHTML = cats.length
    ? `<table><tr><th>Name</th><th>Industry</th><th>Work Type</th><th>Photos / Meas / Sensors</th><th>Min Score</th><th>Actions</th></tr>` +
      cats.map(c => `<tr>
        <td><b>${escHtml(c.name)}</b><br/><span class="muted small">${escHtml(c.description || "")}</span></td>
        <td>${escHtml(c.industry)}</td>
        <td>${escHtml(c.work_type)}</td>
        <td>${(c.required_photos||[]).length} / ${(c.required_measurements||[]).length} / ${(c.required_sensors||[]).length}</td>
        <td><b>${c.min_acceptable_score}</b></td>
        <td>
          ${isAdmin ? `<button class="btn btn-ghost btn-sm" onclick="editCategory(${c.id})">Edit</button>` : ""}
          <button class="btn btn-navy btn-sm" onclick="openCategoryStandards(${c.id})">Standards</button>
        </td>
      </tr>`).join("") + `</table>`
    : `<div class="muted small">No work categories configured yet.</div>`;
}

function updateCatWeightHint() {
  const el = document.getElementById("catWeightSum");
  if (!el) return;
  const arr = (document.getElementById("catWeights")?.value || "")
    .split(",")
    .map(n => Number(n.trim()))
    .filter(n => !Number.isNaN(n));
  const sum = arr.reduce((a, b) => a + b, 0);
  el.textContent = sum;
  el.style.color = Math.abs(sum - 100) < 0.01 ? "var(--ok)" : "var(--danger)";
}

function editCategory(catId) {
  const c = cachedCategories.find(x => x.id === catId);
  if (!c) return;
  editingCategoryId = catId;
  document.getElementById("catFormHeading").textContent = `Edit Category: ${c.name}`;
  document.getElementById("catSaveBtn").textContent = "Update Work Category";
  document.getElementById("catCancelEditBtn").classList.remove("hidden");
  document.getElementById("catName").value = c.name || "";
  const indSel = document.getElementById("catIndustry");
  if ([...indSel.options].some(o => o.value === c.industry)) {
    indSel.value = c.industry;
    document.getElementById("catCustomIndustry").value = "";
  } else {
    document.getElementById("catCustomIndustry").value = c.industry || "";
  }
  document.getElementById("catDept").value = c.department_id || "";
  document.getElementById("catWorkType").value = c.work_type || "";
  document.getElementById("catAssetName").value = c.default_asset_name || "";
  document.getElementById("catMinScore").value = c.min_acceptable_score ?? 75;
  document.getElementById("catInstr").value = c.work_instructions || "";
  document.getElementById("catExpected").value = c.expected_results || "";
  document.getElementById("catMeas").value = (c.required_measurements || [])
    .map(m => `${m.key},${m.unit || ""},${m.min_value ?? ""},${m.max_value ?? ""}`)
    .join("\n");
  document.getElementById("catSensor").value = (c.required_sensors || [])
    .map(s => `${s.sensor_key},${s.unit || ""},${s.min_acceptable ?? ""},${s.max_acceptable ?? ""}`)
    .join("\n");
  const w = c.scoring_weights || {};
  document.getElementById("catWeights").value = [
    w.image_evidence_quality ?? 20, w.checklist_completion ?? 20, w.visual_quality_verification ?? 20,
    w.measurement_compliance ?? 15, w.work_instruction_compliance ?? 10, w.evidence_completeness ?? 15,
  ].join(",");
  updateCatWeightHint();
  document.getElementById("catReqBefore").checked = (c.required_photos || []).some(p => p.evidence_type === "before");
  document.getElementById("catReqDuring").checked = (c.required_photos || []).some(p => p.evidence_type === "during");
  document.getElementById("catReqAfter").checked = (c.required_photos || []).some(p => p.evidence_type === "after");
  document.getElementById("catSupReq").checked = c.supervisor_approval_required !== false;
  const ac = c.acceptance_criteria || {};
  document.getElementById("catMandChk").checked = !!ac.require_all_checklist_pass;
  document.getElementById("catMandIot").checked = !!ac.require_iot_in_range;
  document.getElementById("catMandMeas").checked = !!ac.require_measurements_in_range;
  document.getElementById("categoryBuilderCard").scrollIntoView({ behavior: "smooth" });
}

function cancelEditCategory() {
  editingCategoryId = null;
  document.getElementById("categoryForm").reset();
  document.getElementById("catFormHeading").textContent = "Create Universal Work Category";
  document.getElementById("catSaveBtn").textContent = "Save Work Category";
  document.getElementById("catCancelEditBtn").classList.add("hidden");
  updateCatWeightHint();
}

async function openCategoryStandards(catId) {
  const c = cachedCategories.find(x => x.id === catId);
  const stds = await api.get(`/categories/${catId}/standards`);
  const card = document.getElementById("catStandardsCard");
  card.classList.remove("hidden");
  const isAdmin = currentUser.role === "admin";
  card.innerHTML = `
    <div class="card-head">
      <h3>Inspection Standards: ${escHtml(c?.name || "#" + catId)}</h3>
      <button class="btn btn-ghost btn-sm" onclick="document.getElementById('catStandardsCard').classList.add('hidden')">Close</button>
    </div>
    ${stds.length ? stds.map(s => `<div class="subcard"><div style="display:flex;justify-content:space-between;align-items:center;"><span><b>${escHtml(s.name)}</b> (${escHtml(s.standard_code || "No Code")})</span>${isAdmin ? `<button class="btn btn-danger btn-sm" onclick="deleteCategoryStandard(${s.id}, ${catId})">Delete</button>` : ""}</div><span class="small muted">${escHtml(s.description || "")}</span><br/><span class="small"><b>Mandatory Conditions:</b> ${escHtml((s.mandatory_pass_conditions || []).join(", ") || "None")}</span></div>`).join("") : `<div class="muted small">No inspection standards defined for this category yet.</div>`}
    ${isAdmin ? `
      <form onsubmit="addCategoryStandard(event, ${catId})" style="margin-top:12px;">
        <div class="grid-3">
          <div><label>Standard Name *</label><input id="stdName" required placeholder="e.g. NFPA 70B Thermal Safety" /></div>
          <div><label>Standard Code</label><input id="stdCode" placeholder="NFPA-70B" /></div>
          <div><label>Mandatory Conditions (comma-separated)</label><input id="stdConds" placeholder="Zero arc scorch,Voltage within range" /></div>
        </div>
        <input id="stdDesc" placeholder="Description & compliance criteria" />
        <button type="submit" class="btn btn-teal btn-sm">Add Inspection Standard</button>
      </form>` : ""}
  `;
}

async function deleteCategoryStandard(stdId, catId) {
  try {
    await api.request(`/categories/standards/${stdId}`, { method: "DELETE" });
    toast("Inspection standard removed!");
    await openCategoryStandards(catId);
  } catch (err) { toast(err.message, "err"); }
}

async function addCategoryStandard(e, catId) {
  e.preventDefault();
  try {
    await api.post("/categories/standards", {
      work_category_id: catId,
      name: document.getElementById("stdName").value.trim(),
      standard_code: document.getElementById("stdCode").value.trim() || null,
      description: document.getElementById("stdDesc").value.trim() || null,
      mandatory_pass_conditions: document.getElementById("stdConds").value.split(",").map(s => s.trim()).filter(Boolean),
    });
    toast("Inspection standard added!");
    await openCategoryStandards(catId);
  } catch (err) { toast(err.message, "err"); }
}

async function saveWorkCategory(e) {
  e.preventDefault();
  try {
    const industry = document.getElementById("catCustomIndustry").value.trim() || document.getElementById("catIndustry").value;
    const reqPhotos = [];
    if (document.getElementById("catReqBefore").checked) reqPhotos.push({ evidence_type: "before", label: "Before Work", min_count: 1, required: true });
    if (document.getElementById("catReqDuring").checked) reqPhotos.push({ evidence_type: "during", label: "During Work", min_count: 1, required: true });
    if (document.getElementById("catReqAfter").checked) reqPhotos.push({ evidence_type: "after", label: "After Work", min_count: 1, required: true });

    const reqMeas = [];
    document.getElementById("catMeas").value.split(/\r?\n/).map(l => l.trim()).filter(Boolean).forEach(line => {
      const [k, u = "unit", mn, mx] = line.split(",").map(s => s.trim());
      if (k) reqMeas.push({ key: k, label: k, unit: u || "unit", min_value: mn !== undefined && mn !== "" ? Number(mn) : null, max_value: mx !== undefined && mx !== "" ? Number(mx) : null, required: true });
    });
    const reqSens = [];
    document.getElementById("catSensor").value.split(/\r?\n/).map(l => l.trim()).filter(Boolean).forEach(line => {
      const [k, u = "unit", mn, mx] = line.split(",").map(s => s.trim());
      if (k) reqSens.push({ sensor_key: k, sensor_name: k, sensor_type: k, unit: u || "unit", min_acceptable: mn !== undefined && mn !== "" ? Number(mn) : null, max_acceptable: mx !== undefined && mx !== "" ? Number(mx) : null, required: true });
    });
    const wArr = document.getElementById("catWeights").value.split(",").map(n => Number(n.trim()));
    const scoring_weights = wArr.length === 6 ? {
      image_evidence_quality: wArr[0], checklist_completion: wArr[1], visual_quality_verification: wArr[2],
      measurement_compliance: wArr[3], work_instruction_compliance: wArr[4], evidence_completeness: wArr[5],
    } : null;

    const payload = {
      department_id: document.getElementById("catDept").value ? Number(document.getElementById("catDept").value) : null,
      name: document.getElementById("catName").value.trim(),
      industry,
      work_type: document.getElementById("catWorkType").value.trim(),
      default_asset_name: document.getElementById("catAssetName").value.trim() || null,
      work_instructions: document.getElementById("catInstr").value.trim() || null,
      expected_results: document.getElementById("catExpected").value.trim() || null,
      required_photos: reqPhotos,
      required_measurements: reqMeas,
      required_sensors: reqSens,
      scoring_weights,
      min_acceptable_score: Number(document.getElementById("catMinScore").value || 75),
      supervisor_approval_required: document.getElementById("catSupReq").checked,
      acceptance_criteria: {
        require_all_checklist_pass: document.getElementById("catMandChk").checked,
        require_iot_in_range: document.getElementById("catMandIot").checked,
        require_measurements_in_range: document.getElementById("catMandMeas").checked,
      },
    };
    if (editingCategoryId) {
      await api.put(`/categories/${editingCategoryId}`, payload);
      toast("Work category updated!");
      cancelEditCategory();
    } else {
      await api.post("/categories", payload);
      e.target.reset();
      updateCatWeightHint();
      toast("Universal work category created!");
    }
    await loadCategoriesView();
  } catch (err) { toast(err.message, "err"); }
}

// ---------- CHECKLISTS ----------
async function loadChecklistsView() {
  const isAdmin = currentUser.role === "admin";
  document.getElementById("checklistBuilderCard").classList.toggle("hidden", !isAdmin);
  const filterSel = document.getElementById("chkFilterCat");
  const curFilter = filterSel ? filterSel.value : "";
  const [cats, chks] = await Promise.all([
    api.get("/categories"),
    api.get(curFilter ? `/checklists?work_category_id=${curFilter}` : "/checklists"),
  ]);
  cachedChecklists = chks;
  if (isAdmin) {
    document.getElementById("chkCatSelect").innerHTML = cats.map(c => `<option value="${c.id}">${escHtml(c.name)}</option>`).join("");
  }
  if (filterSel) {
    filterSel.innerHTML = `<option value="">All Categories</option>` + cats.map(c => `<option value="${c.id}" ${String(c.id) === curFilter ? "selected" : ""}>${escHtml(c.name)}</option>`).join("");
  }
  const catNames = Object.fromEntries(cats.map(c => [c.id, c.name]));
  document.getElementById("checklistsListWrap").innerHTML = chks.length
    ? chks.map(c => `<div class="subcard"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;"><span><b>${escHtml(c.title)}</b> <span class="badge">${escHtml(catNames[c.work_category_id] || "Category #" + c.work_category_id)}</span> <span class="badge badge-navy">v${c.version || 1}</span></span>${isAdmin ? `<span class="inline-actions"><button class="btn btn-ghost btn-sm" onclick="editChecklist(${c.id})">Edit</button><button class="btn btn-danger btn-sm" onclick="deleteChecklist(${c.id})">Delete</button></span>` : ""}</div>${c.description ? `<div class="small muted" style="margin-top:4px;">${escHtml(c.description)}</div>` : ""}<ul class="simple-list">${(c.items || []).map(it => `<li>${escHtml(it.item_name)} <span class="muted">(${escHtml(it.item_type)}${it.is_required ? ", required" : ", optional"})</span>${it.acceptance_criteria ? ` — <span class="small">${escHtml(it.acceptance_criteria)}</span>` : ""}</li>`).join("")}</ul></div>`).join("")
    : `<div class="muted small">No checklist templates created yet.</div>`;
}

function editChecklist(chkId) {
  const c = cachedChecklists.find(x => x.id === chkId);
  if (!c) return;
  editingChecklistId = chkId;
  document.getElementById("chkFormHeading").textContent = `Edit Checklist: ${c.title}`;
  document.getElementById("chkSaveBtn").textContent = "Update Checklist Template";
  document.getElementById("chkCancelEditBtn").classList.remove("hidden");
  document.getElementById("chkCatSelect").value = c.work_category_id;
  document.getElementById("chkTitle").value = c.title || "";
  document.getElementById("chkDesc").value = c.description || "";
  draftChecklistItems = (c.items || []).map((it, i) => ({
    item_order: it.item_order || i + 1,
    item_name: it.item_name,
    description: it.description || null,
    item_type: it.item_type,
    is_required: it.is_required !== false,
    options: it.options || [],
    expected_result: it.expected_result || null,
    min_value: it.min_value ?? null,
    max_value: it.max_value ?? null,
    unit: it.unit || null,
    acceptance_criteria: it.acceptance_criteria || null,
  }));
  renderDraftChecklistItems();
  document.getElementById("checklistBuilderCard").scrollIntoView({ behavior: "smooth" });
}

function cancelEditChecklist() {
  editingChecklistId = null;
  draftChecklistItems = [];
  document.getElementById("chkFormHeading").textContent = "Build Dynamic Checklist Template";
  document.getElementById("chkSaveBtn").textContent = "Save Checklist Template";
  document.getElementById("chkCancelEditBtn").classList.add("hidden");
  document.getElementById("chkTitle").value = "";
  document.getElementById("chkDesc").value = "";
  renderDraftChecklistItems();
}

async function deleteChecklist(chkId) {
  try {
    await api.request(`/checklists/${chkId}`, { method: "DELETE" });
    toast("Checklist deactivated!");
    await loadChecklistsView();
  } catch (err) { toast(err.message, "err"); }
}

function renderDraftChecklistItems() {
  document.getElementById("draftChecklistItems").innerHTML = draftChecklistItems
    .map((i, idx) => `<li>${escHtml(i.item_name)} (${escHtml(i.item_type)}, ${i.is_required ? "required" : "optional"}) <button type="button" class="btn btn-ghost btn-sm" style="padding:1px 6px;margin-left:6px;" onclick="removeDraftChecklistItem(${idx})">✕</button></li>`)
    .join("");
}

function removeDraftChecklistItem(idx) {
  draftChecklistItems.splice(idx, 1);
  renderDraftChecklistItems();
}

function addDraftChecklistItem() {
  const name = document.getElementById("chkItemName").value.trim();
  if (!name) return toast("Enter checklist item name.", "err");
  const type = document.getElementById("chkItemType").value;
  const spec = document.getElementById("chkItemSpec").value.trim();
  const unit = document.getElementById("chkItemUnit").value.trim();
  const desc = document.getElementById("chkItemDesc")?.value.trim();
  const accept = document.getElementById("chkItemAccept")?.value.trim();
  const isReq = document.getElementById("chkItemReq") ? document.getElementById("chkItemReq").checked : true;
  const item = {
    item_order: draftChecklistItems.length + 1,
    item_name: name,
    description: desc || null,
    item_type: type,
    is_required: isReq,
    unit: unit || null,
    acceptance_criteria: accept || null,
  };
  if (type === "numeric" && spec.includes("..")) {
    const [mn, mx] = spec.split("..");
    item.min_value = Number(mn);
    item.max_value = Number(mx);
  } else if (type === "dropdown" && spec) {
    item.options = spec.split(",").map(s => s.trim()).filter(Boolean);
  } else if (spec) {
    item.expected_result = spec;
  }
  draftChecklistItems.push(item);
  document.getElementById("chkItemName").value = "";
  document.getElementById("chkItemSpec").value = "";
  if (document.getElementById("chkItemDesc")) document.getElementById("chkItemDesc").value = "";
  if (document.getElementById("chkItemAccept")) document.getElementById("chkItemAccept").value = "";
  renderDraftChecklistItems();
}

async function saveChecklistTemplate() {
  if (!draftChecklistItems.length) return toast("Add at least one checklist item.", "err");
  try {
    const body = {
      work_category_id: Number(document.getElementById("chkCatSelect").value),
      title: document.getElementById("chkTitle").value.trim() || "Inspection Checklist",
      description: document.getElementById("chkDesc").value.trim() || null,
      items: draftChecklistItems,
    };
    if (editingChecklistId) {
      await api.put(`/checklists/${editingChecklistId}`, body);
      toast("Checklist updated!");
      cancelEditChecklist();
    } else {
      await api.post("/checklists", body);
      draftChecklistItems = [];
      document.getElementById("draftChecklistItems").innerHTML = "";
      document.getElementById("chkTitle").value = "";
      document.getElementById("chkDesc").value = "";
      toast("Checklist saved!");
    }
    await loadChecklistsView();
  } catch (err) { toast(err.message, "err"); }
}

// ---------- IOT ----------
async function loadIoTView() {
  const [devs, readings, wos] = await Promise.all([api.get("/iot/devices"), api.get("/iot/readings?limit=30"), api.get("/work-orders")]);
  cachedIoTDevices = devs;
  document.getElementById("iotWoLink").innerHTML = `<option value="">None</option>` + wos.map(w => `<option value="${w.id}">${escHtml(w.work_order_code)} - ${escHtml(w.title)}</option>`).join("");
  const canCfgSensors = currentUser.role === "admin" || currentUser.role === "supervisor";
  document.getElementById("iotDevicesWrap").innerHTML = devs.length
    ? `<table><tr><th>Device UID</th><th>Name</th><th>Type</th><th>Work Order</th><th>Status</th><th>Latest Readings</th><th>Actions</th></tr>` +
      devs.map(d => {
        const latest = (d.latest_readings || []).map(lr => `${escHtml(lr.sensor_key)}: <b>${lr.sensor_value} ${escHtml(lr.unit)}</b>${lr.is_simulated ? " [SIM]" : ""}`).join("<br/>") || "<span class='muted'>None</span>";
        const woOpts = `<option value="">Unlinked</option>` + wos.map(w => `<option value="${w.id}" ${d.assigned_work_order_id === w.id ? "selected" : ""}>${escHtml(w.work_order_code)}</option>`).join("");
        const stOpts = ["online", "offline", "connecting", "error"].map(st => `<option value="${st}" ${d.connection_status === st ? "selected" : ""}>${st.toUpperCase()}</option>`).join("");
        return `<tr><td><b>${escHtml(d.device_uid)}</b></td><td>${escHtml(d.device_name)}</td><td>${escHtml(d.device_type.toUpperCase())}</td><td><select id="iotLinkWo_${d.id}" style="margin:0;width:140px;" onchange="connectIoTDevice(${d.id})">${woOpts}</select></td><td><select id="iotConnSt_${d.id}" style="margin:0;width:115px;" onchange="connectIoTDevice(${d.id})">${stOpts}</select></td><td class="small">${latest}</td><td class="inline-actions" style="flex-wrap:wrap;"><button class="btn btn-ghost btn-sm" onclick="simulateIoTDevice(${d.id})">Sim OK</button><button class="btn btn-teal btn-sm" onclick="openCustomSim(${d.id})">Custom Sim</button>${canCfgSensors ? `<button class="btn btn-navy btn-sm" onclick="openSensorEditor(${d.id})">Sensors</button>` : ""}</td></tr>`;
      }).join("") + `</table>`
    : `<div class="muted small">No IoT devices registered yet.</div>`;

  document.getElementById("iotReadingsWrap").innerHTML = readings.length
    ? `<table><tr><th>Timestamp</th><th>Sensor</th><th>Value</th><th>Range Status</th><th>Source</th></tr>` +
      readings.map(r => `<tr><td class="small">${escHtml(r.recorded_at)}</td><td><b>${escHtml(r.sensor_key)}</b></td><td>${r.sensor_value} ${escHtml(r.unit)}</td><td>${statusBadge(r.is_out_of_range ? "error" : "pass")} ${r.alert_message ? `<span class="small muted">${escHtml(r.alert_message)}</span>` : ""}</td><td>${r.is_simulated ? "Simulated" : "ESP32 Hardware"}</td></tr>`).join("") + `</table>`
    : `<div class="muted small">No sensor readings ingested yet.</div>`;
}

function openCustomSim(deviceId) {
  const dev = cachedIoTDevices.find(d => d.id === deviceId);
  if (!dev) return;
  const wrap = document.getElementById("iotCustomSimWrap");
  wrap.classList.remove("hidden");
  const s0 = (dev.sensors || [])[0] || { sensor_key: "temperature", unit: "C", min_acceptable: 15, max_acceptable: 60 };
  wrap.innerHTML = `
    <div class="subcard">
      <div class="card-head">
        <b>Simulate Custom / Out-of-Range Reading for ${escHtml(dev.device_name)}</b>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('iotCustomSimWrap').classList.add('hidden')">Close</button>
      </div>
      <div class="grid-4" style="align-items:end;">
        <div><label>Sensor Key</label><input id="simKey_${deviceId}" value="${escHtml(s0.sensor_key)}" style="margin:0;" /></div>
        <div><label>Test Value</label><input id="simVal_${deviceId}" type="number" step="any" value="${s0.max_acceptable !== null && s0.max_acceptable !== undefined ? Number(s0.max_acceptable) + 10 : 95}" style="margin:0;" /></div>
        <div><label>Unit</label><input id="simUnit_${deviceId}" value="${escHtml(s0.unit)}" style="margin:0;" /></div>
        <div><button class="btn btn-warn btn-sm" onclick="submitCustomSim(${deviceId})">Send Simulated Reading</button></div>
      </div>
    </div>`;
}

async function submitCustomSim(deviceId) {
  try {
    const key = document.getElementById(`simKey_${deviceId}`).value.trim();
    const val = Number(document.getElementById(`simVal_${deviceId}`).value);
    const unit = document.getElementById(`simUnit_${deviceId}`).value.trim() || "unit";
    const res = await api.post(`/iot/devices/${deviceId}/simulate-reading`, {
      readings: [{ sensor_key: key, sensor_value: val, unit }],
    });
    document.getElementById("iotCustomSimWrap").classList.add("hidden");
    toast(`[SIMULATED] ${key}=${val} ${unit} ingested (alerts: ${res.out_of_range_count}).`, res.out_of_range_count ? "info" : "ok");
    await Promise.all([loadIoTView(), updateUnreadCount()]);
  } catch (err) { toast(err.message, "err"); }
}

function toggleIoTAutoPoll() {
  const checked = document.getElementById("iotAutoPoll")?.checked;
  if (iotPollTimer) { clearInterval(iotPollTimer); iotPollTimer = null; }
  if (checked) {
    iotPollTimer = setInterval(() => {
      if (activeView === "iot") loadIoTView();
    }, 5000);
    toast("Live IoT auto-refresh enabled (5s)", "info");
  }
}

function openSensorEditor(deviceId) {
  const dev = cachedIoTDevices.find(d => d.id === deviceId);
  if (!dev) return;
  const wrap = document.getElementById("iotSensorEditorWrap");
  wrap.classList.remove("hidden");
  const curList = (dev.sensors || []).map(s => `${s.sensor_key},${s.unit},${s.min_acceptable ?? ""},${s.max_acceptable ?? ""}`).join("\n");
  wrap.innerHTML = `
    <div class="subcard">
      <div class="card-head">
        <b>Configure Sensors for ${escHtml(dev.device_name)} (${escHtml(dev.device_uid)})</b>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('iotSensorEditorWrap').classList.add('hidden')">Close</button>
      </div>
      <div class="small muted" style="margin-bottom:6px;">One sensor per line: <code>sensor_key,unit,min_acceptable,max_acceptable</code></div>
      <textarea id="iotSensorLines_${deviceId}" rows="4">${escHtml(curList)}</textarea>
      <button class="btn btn-teal btn-sm" onclick="saveDeviceSensors(${deviceId})">Save Sensor Configuration</button>
    </div>`;
}

async function saveDeviceSensors(deviceId) {
  try {
    const raw = document.getElementById(`iotSensorLines_${deviceId}`).value.trim();
    const sensors = raw.split(/\r?\n/).filter(l => l.trim()).map(line => {
      const [k, u = "unit", mn, mx] = line.split(",").map(s => s.trim());
      return {
        sensor_key: k, sensor_name: k, sensor_type: k, unit: u || "unit",
        min_acceptable: mn !== "" && mn !== undefined ? Number(mn) : null,
        max_acceptable: mx !== "" && mx !== undefined ? Number(mx) : null,
        is_required: true,
      };
    });
    await api.put(`/iot/devices/${deviceId}/sensors`, { sensors });
    document.getElementById("iotSensorEditorWrap").classList.add("hidden");
    toast("Device sensors updated!");
    await loadIoTView();
  } catch (err) { toast(err.message, "err"); }
}

async function registerIoTDevice(e) {
  e.preventDefault();
  try {
    const sk = document.getElementById("iotSKey").value.trim();
    const res = await api.post("/iot/devices/register", {
      device_uid: document.getElementById("iotUid").value.trim(),
      device_name: document.getElementById("iotName").value.trim(),
      device_type: document.getElementById("iotType").value,
      assigned_work_order_id: document.getElementById("iotWoLink").value ? Number(document.getElementById("iotWoLink").value) : null,
      sensors: sk ? [{ sensor_key: sk, sensor_name: sk, sensor_type: sk, unit: document.getElementById("iotSUnit").value.trim() || "unit", min_acceptable: Number(document.getElementById("iotSMin").value), max_acceptable: Number(document.getElementById("iotSMax").value), is_required: true }] : [],
    });
    const box = document.getElementById("iotTokenAlert");
    box.classList.remove("hidden");
    box.textContent = `Registered ${res.device_uid}! Save One-Time Device Token for ESP32 firmware: ${res.device_token}`;
    e.target.reset();
    toast("ESP32 device registered!");
    await loadIoTView();
  } catch (err) { toast(err.message, "err"); }
}

async function simulateIoTDevice(deviceId) {
  try {
    const res = await api.post(`/iot/devices/${deviceId}/simulate-reading`, {});
    toast(`[SIMULATED] Sent ${res.ingested_count} reading(s) from ${res.device_uid}.`);
    await loadIoTView();
  } catch (err) { toast(err.message, "err"); }
}

async function connectIoTDevice(deviceId) {
  try {
    const woVal = document.getElementById(`iotLinkWo_${deviceId}`)?.value;
    const stVal = document.getElementById(`iotConnSt_${deviceId}`)?.value || "online";
    await api.post(`/iot/devices/${deviceId}/connect`, {
      work_order_id: woVal ? Number(woVal) : null,
      connection_status: stVal,
    });
    toast(`IoT device updated (${stVal.toUpperCase()})!`);
    await loadIoTView();
  } catch (err) { toast(err.message, "err"); }
}

// ---------- REPORTS ----------
async function loadReportsView() {
  const [reps, wos] = await Promise.all([api.get("/reports"), api.get("/work-orders")]);
  document.getElementById("reportWoSelect").innerHTML = wos.map(w => `<option value="${w.id}">${escHtml(w.work_order_code)} - ${escHtml(w.title)}</option>`).join("");
  document.getElementById("reportsListWrap").innerHTML = reps.length
    ? `<table><tr><th>Report Code</th><th>Work Order</th><th>Quality Score</th><th>Decision</th><th>Generated</th><th>Download</th></tr>` +
      reps.map(r => `<tr><td><b>${escHtml(r.report_code)}</b></td><td>#${r.work_order_id}</td><td>${r.quality_score ?? "N/A"}</td><td>${statusBadge(r.final_decision || "")}</td><td class="small">${escHtml(r.generated_at)}</td><td><button class="btn btn-navy btn-sm" onclick="downloadPdfFile('${escHtml(r.download_url)}','${escHtml(r.report_code)}.pdf')">Download PDF</button></td></tr>`).join("") + `</table>`
    : `<div class="muted small">No PDF reports generated yet.</div>`;
}

async function generateSelectedReport() {
  const woId = document.getElementById("reportWoSelect").value;
  if (!woId) return toast("Select a work order first.", "err");
  await generatePdfForWo(Number(woId));
  await loadReportsView();
}

async function downloadPdfFile(url, filename) {
  try {
    const blobUrl = await api.fetchBlobUrl(url);
    const a = document.createElement("a");
    a.href = blobUrl;
    a.download = filename;
    a.click();
  } catch (err) { toast(err.message, "err"); }
}

// ---------- ORGANIZATION ----------
async function loadOrganizationView() {
  const [comp, inds, depts, assets, users] = await Promise.all([
    api.get("/admin/company"), api.get("/admin/industries"), api.get("/admin/departments"), api.get("/assets"), api.get("/admin/users"),
  ]);
  document.getElementById("orgCompName").value = comp.name || "";
  document.getElementById("orgCompInd").value = comp.industry_focus || "";
  document.getElementById("orgCompAddr").value = comp.address || "";
  document.getElementById("orgCompEmail").value = comp.contact_email || "";
  document.getElementById("orgCompPhone").value = comp.contact_phone || "";

  document.getElementById("orgIndustriesWrap").innerHTML = inds.map(i => `<span class="badge">${escHtml(i.name)}</span>`).join("");
  document.getElementById("orgDeptsWrap").innerHTML = depts.map(d => `<span class="badge badge-navy">${escHtml(d.name)}</span>`).join("");
  document.getElementById("newUsrDept").innerHTML = `<option value="">Unassigned</option>` + depts.map(d => `<option value="${d.id}">${escHtml(d.name)}</option>`).join("");
  document.getElementById("orgAssetsWrap").innerHTML = assets.length
    ? `<table><tr><th>Code</th><th>Name</th><th>Location</th></tr>${assets.map(a => `<tr><td><b>${escHtml(a.asset_code)}</b></td><td>${escHtml(a.name)}</td><td class="small">${escHtml(a.location || "-")}</td></tr>`).join("")}</table>`
    : `<div class="muted small">No assets registered yet.</div>`;
  document.getElementById("orgUsersWrap").innerHTML = `<table><tr><th>User</th><th>Role</th><th>Dept</th><th>Status</th><th>Action</th></tr>${users.map(u => `<tr>
    <td><b>${escHtml(u.full_name)}</b><br/><span class="small muted">${escHtml(u.email)}</span></td>
    <td><select style="margin:0;width:120px;" onchange="updateUserAttr(${u.id}, {role: this.value})">
      <option value="technician" ${u.role === "technician" ? "selected" : ""}>Technician</option>
      <option value="supervisor" ${u.role === "supervisor" ? "selected" : ""}>Supervisor</option>
      <option value="admin" ${u.role === "admin" ? "selected" : ""}>Admin</option>
    </select></td>
    <td><select style="margin:0;width:130px;" onchange="updateUserAttr(${u.id}, {department_id: this.value ? Number(this.value) : null})">
      <option value="">None</option>
      ${depts.map(d => `<option value="${d.id}" ${u.department_id === d.id ? "selected" : ""}>${escHtml(d.name)}</option>`).join("")}
    </select></td>
    <td>${statusBadge(u.is_active ? "online" : "offline")}</td>
    <td><button class="btn btn-ghost btn-sm" onclick="toggleUserStatus(${u.id}, ${!u.is_active})">${u.is_active ? "Disable" : "Enable"}</button></td>
  </tr>`).join("")}</table>`;
}

async function updateUserAttr(userId, body) {
  try {
    await api.put(`/admin/users/${userId}`, body);
    toast("User updated!");
  } catch (err) {
    toast(err.message, "err");
    await loadOrganizationView();
  }
}

async function updateCompanyProfile(e) {
  e.preventDefault();
  try {
    currentCompany = await api.put("/admin/company", {
      name: document.getElementById("orgCompName").value.trim(),
      industry_focus: document.getElementById("orgCompInd").value.trim(),
      address: document.getElementById("orgCompAddr").value.trim(),
      contact_email: document.getElementById("orgCompEmail").value.trim(),
      contact_phone: document.getElementById("orgCompPhone").value.trim(),
    });
    document.getElementById("sbCompany").textContent = currentCompany.name;
    toast("Company profile updated!");
  } catch (err) { toast(err.message, "err"); }
}

async function addIndustry(e) {
  e.preventDefault();
  try {
    await api.post("/admin/industries", { name: document.getElementById("newIndName").value.trim() });
    document.getElementById("newIndName").value = "";
    toast("Industry added!");
    await loadOrganizationView();
  } catch (err) { toast(err.message, "err"); }
}

async function addDepartment(e) {
  e.preventDefault();
  try {
    await api.post("/admin/departments", { name: document.getElementById("newDeptName").value.trim() });
    document.getElementById("newDeptName").value = "";
    toast("Department added!");
    await loadOrganizationView();
  } catch (err) { toast(err.message, "err"); }
}

async function addAsset(e) {
  e.preventDefault();
  try {
    await api.post("/assets", {
      asset_code: document.getElementById("newAssetCode").value.trim(),
      name: document.getElementById("newAssetName").value.trim(),
      location: document.getElementById("newAssetLoc").value.trim() || null,
    });
    e.target.reset();
    toast("Asset registered!");
    await loadOrganizationView();
  } catch (err) { toast(err.message, "err"); }
}

async function addUser(e) {
  e.preventDefault();
  try {
    await api.post("/admin/users", {
      full_name: document.getElementById("newUsrName").value.trim(),
      email: document.getElementById("newUsrEmail").value.trim(),
      password: document.getElementById("newUsrPass").value,
      role: document.getElementById("newUsrRole").value,
      department_id: document.getElementById("newUsrDept").value ? Number(document.getElementById("newUsrDept").value) : null,
    });
    e.target.reset();
    toast("User created!");
    await loadOrganizationView();
  } catch (err) { toast(err.message, "err"); }
}

async function toggleUserStatus(userId, active) {
  try {
    await api.put(`/admin/users/${userId}`, { is_active: active });
    await loadOrganizationView();
  } catch (err) { toast(err.message, "err"); }
}

// ---------- NOTIFICATIONS & PROFILE ----------
async function loadNotificationsView() {
  const items = await api.get("/notifications");
  document.getElementById("notificationsListWrap").innerHTML = items.length
    ? items.map(n => `<div class="subcard" style="${n.is_read ? "" : "border-left:4px solid var(--teal);"}"><div style="display:flex;justify-content:space-between;"><b>${escHtml(n.title)}</b><span class="small muted">${escHtml(n.created_at)}</span></div><div>${escHtml(n.message)}</div>${!n.is_read ? `<button class="btn btn-ghost btn-sm" style="margin-top:6px;" onclick="markNotifRead(${n.id})">Mark Read</button>` : ""}</div>`).join("")
    : `<div class="muted small">No notifications yet.</div>`;
}

async function markNotifRead(id) {
  await api.post(`/notifications/${id}/read`);
  await Promise.all([loadNotificationsView(), updateUnreadCount()]);
}

async function markAllNotificationsRead() {
  try {
    const res = await api.post("/notifications/read-all");
    toast(`Marked ${res.marked_read} notification(s) as read.`);
    await Promise.all([loadNotificationsView(), updateUnreadCount()]);
  } catch (err) { toast(err.message, "err"); }
}

async function loadProfileView() {
  document.getElementById("profName").value = currentUser.full_name || "";
  document.getElementById("profPhone").value = currentUser.phone || "";
  document.getElementById("profEmail").value = currentUser.email || "";
  document.getElementById("profRole").value = (currentUser.role || "").toUpperCase();
  const apiUrlEl = document.getElementById("settingsApiUrl");
  if (apiUrlEl) apiUrlEl.value = api.baseUrl || "";
  await checkSystemHealth();
}

function saveBackendSettings() {
  const val = document.getElementById("settingsApiUrl").value;
  api.setBaseUrl(val);
  toast(api.baseUrl ? `Backend URL saved: ${api.baseUrl}` : "Using same-origin proxy (/api/v1)");
  checkSystemHealth();
}

async function updateMyProfile(e) {
  e.preventDefault();
  try {
    currentUser = await api.put("/auth/me", {
      full_name: document.getElementById("profName").value.trim(),
      phone: document.getElementById("profPhone").value.trim(),
    });
    document.getElementById("userChip").textContent = `${currentUser.full_name} • ${currentUser.role.toUpperCase()}`;
    toast("Profile updated!");
  } catch (err) { toast(err.message, "err"); }
}

async function checkSystemHealth() {
  try {
    const h = await api.get("/health");
    document.getElementById("healthOutput").textContent = JSON.stringify(h, null, 2);
    document.getElementById("healthBadge").textContent = `API Online (${h.ai_vision_provider})`;
  } catch (err) {
    document.getElementById("healthOutput").textContent = err.message;
  }
}

if (api.accessToken) enterWorkspace();
