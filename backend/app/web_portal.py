"""Interactive ProofOps AI Web Console served at GET / alongside the REST API & Swagger UI."""

PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ProofOps AI – Universal Work Quality Verification Platform</title>
  <style>
    :root {
      --navy: #0F2744;
      --teal: #0D9488;
      --teal-light: #CCFBF1;
      --bg: #F4F6F9;
      --card: #FFFFFF;
      --border: #E2E8F0;
      --text: #0F172A;
      --muted: #64748B;
      --danger: #DC2626;
      --warn: #D97706;
      --ok: #16A34A;
    }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header {
      background: var(--navy); color: #fff; padding: 14px 24px;
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
    }
    header h1 { margin: 0; font-size: 20px; }
    header .sub { font-size: 12px; color: var(--teal-light); }
    .nav-links a, .nav-links button {
      color: #fff; background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.2);
      padding: 7px 12px; border-radius: 8px; text-decoration: none; cursor: pointer; font-size: 13px; margin-left: 6px;
    }
    main { max-width: 1240px; margin: 20px auto; padding: 0 16px; }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 18px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; }
    .kpi { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; }
    .kpi .val { font-size: 24px; font-weight: 800; color: var(--navy); }
    .kpi .lbl { font-size: 12px; color: var(--muted); margin-top: 4px; }
    .row { display: flex; gap: 12px; flex-wrap: wrap; }
    .col { flex: 1; min-width: 260px; }
    input, select, textarea {
      width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px;
      margin: 4px 0 10px; font-size: 13.5px;
    }
    label { font-size: 12.5px; font-weight: 600; color: var(--navy); }
    button.btn {
      background: var(--navy); color: #fff; border: none; padding: 8px 14px; border-radius: 8px;
      cursor: pointer; font-weight: 600; font-size: 13px; margin-right: 4px; margin-bottom: 4px;
    }
    button.teal { background: var(--teal); }
    button.warn { background: var(--warn); }
    button.danger { background: var(--danger); }
    button.ok { background: var(--ok); }
    button.ghost { background: #E2E8F0; color: var(--text); }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
    .tab { padding: 8px 14px; border-radius: 8px; background: #E2E8F0; border: none; cursor: pointer; font-weight: 600; }
    .tab.active { background: var(--navy); color: #fff; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 8px 7px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { color: var(--muted); font-weight: 700; }
    .badge {
      display: inline-block; padding: 3px 9px; border-radius: 12px; font-size: 11px; font-weight: 700;
      background: var(--teal-light); color: var(--navy);
    }
    .badge.err { background: #FEE2E2; color: var(--danger); }
    .badge.warn { background: #FEF3C7; color: #92400E; }
    .badge.ok { background: #DCFCE7; color: #166534; }
    .hidden { display: none; }
    .msg { padding: 10px 12px; border-radius: 8px; margin-bottom: 10px; font-size: 13px; }
    .msg.err { background: #FEE2E2; color: var(--danger); }
    .msg.ok { background: #DCFCE7; color: #166534; }
    img.ev-thumb { max-width: 190px; max-height: 140px; object-fit: cover; border-radius: 8px; border: 1px solid var(--border); margin: 4px; }
    .chk-row { border: 1px solid var(--border); border-radius: 8px; padding: 10px; margin-bottom: 8px; background: #F8FAFC; }
  </style>
</head>
<body>
<header>
  <div>
    <h1>ProofOps AI</h1>
    <div class="sub">Don't just say the work is done — assess its quality with evidence.</div>
  </div>
  <div class="nav-links">
    <span id="userBadge" class="sub" style="margin-right:8px;"></span>
    <a href="/docs" target="_blank">API Swagger Docs</a>
    <a href="/health" target="_blank">Health</a>
    <button id="logoutBtn" class="hidden" onclick="logout()">Log Out</button>
  </div>
</header>

<main>
  <div id="alertBox"></div>

  <!-- AUTH VIEW -->
  <section id="authView" class="row">
    <div class="card col">
      <h2>Sign In</h2>
      <label>Email</label>
      <input id="loginEmail" type="email" placeholder="admin@apex.example" />
      <label>Password</label>
      <input id="loginPass" type="password" placeholder="Password" />
      <button class="btn teal" onclick="login()">Log In</button>
      <button class="btn ghost" onclick="toggleForgot()">Forgot Password?</button>
      <div style="margin-top:12px;font-size:12px;color:var(--muted);">
        Seeded sample accounts (if <code>seed_data.py</code> was run):
        <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;">
          <button class="btn ghost" onclick="fillCreds('admin@apex.example','Admin@123')">Admin Demo</button>
          <button class="btn ghost" onclick="fillCreds('supervisor@apex.example','Super@123')">Supervisor Demo</button>
          <button class="btn ghost" onclick="fillCreds('tech@apex.example','Tech@123')">Technician Demo</button>
        </div>
      </div>
      <div id="forgotPanel" class="hidden" style="margin-top:14px;border-top:1px solid var(--border);padding-top:12px;">
        <h3>Reset Password</h3>
        <label>Account Email</label>
        <input id="fpEmail" type="email" />
        <button class="btn" onclick="requestReset()">Send Reset Code</button>
        <div id="fpCodeBox" class="hidden">
          <label>Reset Code</label>
          <input id="fpCode" />
          <label>New Password</label>
          <input id="fpNewPass" type="password" />
          <button class="btn teal" onclick="confirmReset()">Update Password</button>
        </div>
      </div>
    </div>
    <div class="card col">
      <h2>Register New Company</h2>
      <label>Company Name</label>
      <input id="regCompany" placeholder="Acme Industrial Services" />
      <label>Industry Focus</label>
      <input id="regIndustry" placeholder="Manufacturing, Electrical, IT" />
      <label>Admin Full Name</label>
      <input id="regAdminName" placeholder="Full Name" />
      <label>Admin & Contact Email</label>
      <input id="regEmail" type="email" placeholder="admin@company.com" />
      <label>Password</label>
      <input id="regPass" type="password" placeholder="Minimum 6 characters" />
      <button class="btn" onclick="registerCompany()">Create Company Workspace</button>
    </div>
  </section>

  <!-- APP VIEW -->
  <section id="appView" class="hidden">
    <div class="tabs">
      <button class="tab active" onclick="showTab('dashboardTab', this)">Dashboard</button>
      <button class="tab" onclick="showTab('workOrdersTab', this)">Work Orders</button>
      <button class="tab" onclick="showTab('categoriesTab', this)">Categories & Checklists</button>
      <button class="tab" id="orgTabBtn" onclick="showTab('orgTab', this)">Organization & Assets</button>
      <button class="tab" onclick="showTab('iotTab', this)">IoT & ESP32</button>
      <button class="tab" onclick="showTab('reportsTab', this)">PDF Reports</button>
    </div>

    <div id="dashboardTab">
      <div id="kpiGrid" class="grid"></div>
      <div class="row" style="margin-top:14px;">
        <div class="card col">
          <h3>Quality Distribution & Performance</h3>
          <div id="perfSummary">Loading...</div>
        </div>
        <div class="card col">
          <h3>My Notifications</h3>
          <div id="notifList">Loading...</div>
        </div>
      </div>
      <div class="card">
        <h3>Recent Audit Trail</h3>
        <div id="auditList">Loading...</div>
      </div>
    </div>

    <div id="workOrdersTab" class="hidden">
      <div class="card" id="createWoCard">
        <h3>Create Work Order</h3>
        <div class="row">
          <div class="col"><label>Category</label><select id="woCategory"></select></div>
          <div class="col"><label>Department</label><select id="woDept"></select></div>
          <div class="col"><label>Asset</label><select id="woAsset"></select></div>
        </div>
        <div class="row">
          <div class="col"><label>Title</label><input id="woTitle" placeholder="Inspect Panel / Equipment" /></div>
          <div class="col"><label>Priority</label>
            <select id="woPriority">
              <option value="medium">Medium</option><option value="high">High</option>
              <option value="critical">Critical</option><option value="low">Low</option>
            </select>
          </div>
          <div class="col"><label>Assign Technician</label><select id="woTech"></select></div>
          <div class="col"><label>Assign Supervisor</label><select id="woSup"></select></div>
        </div>
        <label>Description</label>
        <input id="woDesc" placeholder="Work scope & site details" />
        <button class="btn teal" onclick="createWorkOrder()">Create Work Order</button>
      </div>
      <div class="card">
        <h3>Work Orders</h3>
        <div id="woTableWrap"></div>
      </div>
      <div class="card hidden" id="woDetailCard"></div>
    </div>

    <div id="categoriesTab" class="hidden">
      <div class="card" id="createCatCard">
        <h3>Create Universal Work Category</h3>
        <div class="row">
          <div class="col"><label>Name *</label><input id="catName" placeholder="e.g. Substation Transformer Check" /></div>
          <div class="col"><label>Industry *</label><select id="catIndustrySelect"></select></div>
          <div class="col"><label>Work Type *</label><input id="catType" placeholder="e.g. Preventive Inspection" /></div>
        </div>
        <div class="row">
          <div class="col"><label>Department</label><select id="catDept"></select></div>
          <div class="col"><label>Default Asset Name</label><input id="catAssetName" placeholder="e.g. Distribution Panel" /></div>
          <div class="col"><label>Min Acceptable Score (0-100)</label><input id="catMinScore" type="number" value="75" /></div>
        </div>
        <label>Work Instructions</label>
        <textarea id="catInstr" rows="2" placeholder="Step-by-step technician instructions"></textarea>
        <div class="row">
          <div class="col"><label>Required Measurement (Key,Unit,Min,Max optional)</label><input id="catMeasSpec" placeholder="e.g. voltage,V,215,245" /></div>
          <div class="col"><label>Required IoT Sensor (Key,Unit,Min,Max optional)</label><input id="catSensorSpec" placeholder="e.g. temperature,C,15,55" /></div>
        </div>
        <button class="btn teal" onclick="createCategory()">Create Work Category</button>
      </div>

      <div class="card" id="createChkCard">
        <h3>Dynamic Checklist Builder</h3>
        <div class="row">
          <div class="col"><label>Work Category</label><select id="chkCat"></select></div>
          <div class="col"><label>Checklist Title</label><input id="chkTitle" placeholder="Safety & Quality Verification Checklist" /></div>
        </div>
        <div class="row">
          <div class="col"><label>Item Name</label><input id="chkItemName" placeholder="e.g. LOTO verified" /></div>
          <div class="col"><label>Field Type</label>
            <select id="chkItemType">
              <option value="yes_no">Yes / No</option><option value="pass_fail">Pass / Fail</option>
              <option value="numeric">Numeric</option><option value="dropdown">Dropdown</option>
              <option value="text">Text</option><option value="image">Image Evidence</option>
              <option value="datetime">Date & Time</option><option value="notes">Notes</option>
            </select>
          </div>
          <div class="col"><label>Expected / Range (e.g. yes or 40..80 PSI)</label><input id="chkItemExp" placeholder="yes" /></div>
        </div>
        <button class="btn ghost" onclick="addDraftChecklistItem()">+ Add Item to Template</button>
        <button class="btn teal" onclick="saveChecklist()">Save Checklist</button>
        <ul id="draftChkItems" style="font-size:13px;"></ul>
      </div>

      <div class="card">
        <h3>Configured Work Categories</h3>
        <div id="catList"></div>
      </div>
    </div>

    <div id="orgTab" class="hidden">
      <div class="row">
        <div class="card col">
          <h3>Company Profile</h3>
          <label>Company Name</label><input id="compName" />
          <label>Industry Focus</label><input id="compIndustry" />
          <label>Address</label><input id="compAddr" />
          <label>Contact Email</label><input id="compEmail" />
          <button class="btn teal" onclick="updateCompany()">Save Company Info</button>
        </div>
        <div class="card col">
          <h3>Add Industry</h3>
          <label>Industry Name</label><input id="indName" placeholder="e.g. Renewable Solar Operations" />
          <label>Description</label><input id="indDesc" />
          <button class="btn teal" onclick="createIndustry()">Add Industry</button>
          <div id="indList" style="margin-top:10px;font-size:12px;"></div>
        </div>
      </div>
      <div class="row">
        <div class="card col">
          <h3>Departments</h3>
          <label>Name</label><input id="deptName" placeholder="Electrical Maintenance" />
          <label>Description</label><input id="deptDesc" />
          <button class="btn teal" onclick="createDepartment()">Add Department</button>
          <div id="deptList" style="margin-top:10px;"></div>
        </div>
        <div class="card col">
          <h3>Assets & Equipment</h3>
          <div class="row">
            <div class="col"><label>Asset Code</label><input id="assetCode" placeholder="PMP-101" /></div>
            <div class="col"><label>Asset Name</label><input id="assetName" placeholder="Booster Pump #101" /></div>
          </div>
          <label>Location</label><input id="assetLoc" placeholder="Plant 1 - Floor 2" />
          <button class="btn teal" onclick="createAsset()">Add Asset</button>
          <div id="assetList" style="margin-top:10px;"></div>
        </div>
      </div>
      <div class="card">
        <h3>Company Users</h3>
        <div class="row">
          <div class="col"><label>Full Name</label><input id="usrName" /></div>
          <div class="col"><label>Email</label><input id="usrEmail" type="email" /></div>
          <div class="col"><label>Password</label><input id="usrPass" type="password" /></div>
          <div class="col"><label>Role</label>
            <select id="usrRole"><option value="technician">Technician</option><option value="supervisor">Supervisor</option><option value="admin">Admin</option></select>
          </div>
        </div>
        <button class="btn teal" onclick="createUser()">Create User</button>
        <div id="usersList" style="margin-top:12px;"></div>
      </div>
    </div>

    <div id="iotTab" class="hidden">
      <div class="card">
        <h3>Register ESP32 / ESP32-CAM Device</h3>
        <div class="row">
          <div class="col"><label>Device UID</label><input id="iotUid" placeholder="ESP32-NODE-01" /></div>
          <div class="col"><label>Device Name</label><input id="iotName" placeholder="Line Pressure Sensor" /></div>
          <div class="col"><label>Type</label><select id="iotType"><option value="esp32">ESP32 Sensor Node</option><option value="esp32_cam">ESP32-CAM</option></select></div>
          <div class="col"><label>Link Work Order</label><select id="iotWo"></select></div>
        </div>
        <div class="row">
          <div class="col"><label>Sensor Key</label><input id="iotSKey" value="temperature" /></div>
          <div class="col"><label>Unit</label><input id="iotSUnit" value="C" /></div>
          <div class="col"><label>Min Acceptable</label><input id="iotSMin" type="number" value="15" /></div>
          <div class="col"><label>Max Acceptable</label><input id="iotSMax" type="number" value="60" /></div>
        </div>
        <button class="btn teal" onclick="registerIoT()">Register Device</button>
        <div id="iotTokenBox" class="msg ok hidden" style="margin-top:8px;"></div>
      </div>
      <div class="card">
        <h3>IoT Devices (ESP32 / ESP32-CAM)</h3>
        <div id="iotDevicesList"></div>
      </div>
      <div class="card">
        <h3>Latest Sensor Readings</h3>
        <div id="iotReadingsList"></div>
      </div>
    </div>

    <div id="reportsTab" class="hidden">
      <div class="card">
        <h3>Generated PDF Quality Reports</h3>
        <div id="reportsList"></div>
      </div>
    </div>
  </section>
</main>

<script>
const API = "/api/v1";
let token = localStorage.getItem("poa_token");
let currentUser = null;
let draftItems = [];

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

function alertMsg(txt, ok = false) {
  const box = document.getElementById("alertBox");
  box.innerHTML = txt ? `<div class="msg ${ok ? 'ok' : 'err'}">${esc(txt)}</div>` : "";
}

async function api(path, opts = {}) {
  const headers = opts.headers || {};
  if (!(opts.body instanceof FormData) && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(API + path, { ...opts, headers });
  if (!res.ok) {
    let err = `HTTP ${res.status}`;
    try { const j = await res.json(); err = j.detail || err; } catch {}
    throw new Error(err);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res;
}

function fillCreds(e, p) {
  document.getElementById("loginEmail").value = e;
  document.getElementById("loginPass").value = p;
}

function toggleForgot() {
  document.getElementById("forgotPanel").classList.toggle("hidden");
}

async function requestReset() {
  try {
    const r = await api("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email: document.getElementById("fpEmail").value }) });
    document.getElementById("fpCodeBox").classList.remove("hidden");
    alertMsg(r.dev_reset_code ? `${r.message} Code: ${r.dev_reset_code}` : r.message, true);
  } catch (e) { alertMsg(e.message); }
}

async function confirmReset() {
  try {
    await api("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("fpEmail").value,
        reset_token: document.getElementById("fpCode").value,
        new_password: document.getElementById("fpNewPass").value
      })
    });
    alertMsg("Password updated! Sign in with your new password.", true);
    document.getElementById("forgotPanel").classList.add("hidden");
  } catch (e) { alertMsg(e.message); }
}

async function login() {
  alertMsg("");
  try {
    const data = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email: document.getElementById("loginEmail").value, password: document.getElementById("loginPass").value })
    });
    token = data.access_token;
    localStorage.setItem("poa_token", token);
    await enterApp();
  } catch (e) { alertMsg(e.message); }
}

async function registerCompany() {
  alertMsg("");
  try {
    const email = document.getElementById("regEmail").value;
    const data = await api("/auth/register-company", {
      method: "POST",
      body: JSON.stringify({
        company_name: document.getElementById("regCompany").value,
        industry_focus: document.getElementById("regIndustry").value,
        contact_email: email,
        admin_full_name: document.getElementById("regAdminName").value,
        admin_email: email,
        admin_password: document.getElementById("regPass").value
      })
    });
    token = data.access_token;
    localStorage.setItem("poa_token", token);
    await enterApp();
  } catch (e) { alertMsg(e.message); }
}

function logout() {
  token = null;
  currentUser = null;
  localStorage.removeItem("poa_token");
  document.getElementById("authView").classList.remove("hidden");
  document.getElementById("appView").classList.add("hidden");
  document.getElementById("logoutBtn").classList.add("hidden");
  document.getElementById("userBadge").textContent = "";
}

async function enterApp() {
  try {
    currentUser = await api("/auth/me");
    document.getElementById("authView").classList.add("hidden");
    document.getElementById("appView").classList.remove("hidden");
    document.getElementById("logoutBtn").classList.remove("hidden");
    document.getElementById("userBadge").textContent = `${currentUser.full_name} (${currentUser.role.toUpperCase()})`;
    const isAdmin = currentUser.role === "admin";
    const isTech = currentUser.role === "technician";
    document.getElementById("createWoCard").style.display = isTech ? "none" : "block";
    document.getElementById("createCatCard").style.display = isAdmin ? "block" : "none";
    document.getElementById("createChkCard").style.display = isAdmin ? "block" : "none";
    document.getElementById("orgTabBtn").style.display = isAdmin ? "inline-block" : "none";
    await refreshAll();
  } catch (e) { logout(); }
}

function showTab(id, btn) {
  ["dashboardTab","workOrdersTab","categoriesTab","orgTab","iotTab","reportsTab"].forEach(t => {
    document.getElementById(t).classList.toggle("hidden", t !== id);
  });
  document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
}

async function refreshAll() {
  const tasks = [loadDashboard(), loadCategories(), loadWorkOrders(), loadIoT(), loadReports()];
  if (currentUser.role === "admin") tasks.push(loadOrg());
  await Promise.all(tasks);
}

async function loadDashboard() {
  const kpiGrid = document.getElementById("kpiGrid");
  if (currentUser.role === "technician") {
    const wos = await api("/work-orders");
    kpiGrid.innerHTML = `
      <div class="kpi"><div class="val">${wos.length}</div><div class="lbl">My Assigned Work Orders</div></div>
      <div class="kpi"><div class="val">${wos.filter(w=>w.status==='in_progress').length}</div><div class="lbl">In Progress</div></div>
      <div class="kpi"><div class="val">${wos.filter(w=>w.status==='rework_required').length}</div><div class="lbl">Rework Required</div></div>
    `;
    document.getElementById("perfSummary").innerHTML = "Technician workspace active.";
  } else {
    const d = await api("/admin/dashboard");
    const k = d.kpis;
    kpiGrid.innerHTML = [
      ["Total Work Orders", k.total_work_orders],
      ["Assigned", k.assigned_work],
      ["In Progress", k.in_progress],
      ["Pending Review", k.pending_supervisor_review],
      ["Approved / Done", k.approved_work],
      ["Rework Required", k.rework_required],
      ["Active IoT Devices", k.active_iot_devices],
      ["Avg Quality Score", k.average_quality_score !== null ? k.average_quality_score + "%" : "N/A"]
    ].map(([l,v]) => `<div class="kpi"><div class="val">${esc(v)}</div><div class="lbl">${esc(l)}</div></div>`).join("");
    const dist = d.charts.quality_score_distribution || {};
    const depts = d.charts.department_performance || [];
    document.getElementById("perfSummary").innerHTML =
      `<div><b>Score Distribution:</b> 90-100 (${dist['90_100']||0}), 75-89 (${dist['75_89']||0}), 50-74 (${dist['50_74']||0}), &lt;50 (${dist['below_50']||0})</div>` +
      (depts.length ? `<ul>${depts.map(dp => `<li><b>${esc(dp.department)}</b>: ${dp.total_work_orders} WOs (Avg: ${dp.avg_quality_score ?? 'N/A'}%)</li>`).join("")}</ul>` : "");
  }

  const notifs = await api("/notifications");
  document.getElementById("notifList").innerHTML = notifs.length
    ? notifs.slice(0, 6).map(n => `<div style="margin-bottom:6px;"><b>${esc(n.title)}</b><br/><small>${esc(n.message)}</small></div>`).join("")
    : "No notifications.";

  const logs = await api("/audit?limit=15");
  document.getElementById("auditList").innerHTML = logs.length
    ? `<table><tr><th>Time</th><th>Action</th><th>Entity</th><th>Details</th></tr>` +
      logs.map(l => `<tr><td>${esc(l.created_at)}</td><td>${esc(l.action)}</td><td>${esc(l.entity_type)} #${l.entity_id ?? '-'}</td><td>${esc(JSON.stringify(l.details))}</td></tr>`).join("") + `</table>`
    : "No audit events yet.";
}

async function loadCategories() {
  const [cats, inds, depts] = await Promise.all([
    api("/categories"),
    api("/admin/industries"),
    api("/admin/departments"),
  ]);
  const catOpts = cats.map(c => `<option value="${c.id}">${esc(c.name)} (${esc(c.industry)})</option>`).join("");
  document.getElementById("woCategory").innerHTML = catOpts;
  document.getElementById("chkCat").innerHTML = catOpts;
  document.getElementById("catIndustrySelect").innerHTML = inds.map(i => `<option value="${esc(i.name)}">${esc(i.name)}</option>`).join("");
  const deptOpts = `<option value="">None</option>` + depts.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("");
  document.getElementById("woDept").innerHTML = deptOpts;
  document.getElementById("catDept").innerHTML = deptOpts;
  document.getElementById("catList").innerHTML = cats.length
    ? `<table><tr><th>Name</th><th>Industry</th><th>Work Type</th><th>Min Score</th><th>Sensors</th></tr>` +
      cats.map(c => `<tr><td><b>${esc(c.name)}</b></td><td>${esc(c.industry)}</td><td>${esc(c.work_type)}</td><td>${c.min_acceptable_score}</td><td>${(c.required_sensors||[]).length}</td></tr>`).join("") + `</table>`
    : "No categories created yet.";

  if (currentUser.role !== "technician") {
    const [assets, users] = await Promise.all([api("/assets"), api("/admin/users")]);
    document.getElementById("woAsset").innerHTML = `<option value="">None</option>` + assets.map(a => `<option value="${a.id}">${esc(a.asset_code)} - ${esc(a.name)}</option>`).join("");
    document.getElementById("woTech").innerHTML = `<option value="">Unassigned</option>` + users.filter(u => u.role === "technician").map(u => `<option value="${u.id}">${esc(u.full_name)}</option>`).join("");
    document.getElementById("woSup").innerHTML = `<option value="">Any Supervisor</option>` + users.filter(u => u.role === "supervisor" || u.role === "admin").map(u => `<option value="${u.id}">${esc(u.full_name)}</option>`).join("");
  }
}

async function createCategory() {
  try {
    const measSpec = document.getElementById("catMeasSpec").value.trim();
    const reqMeas = [];
    if (measSpec) {
      const [k, u = "unit", mn, mx] = measSpec.split(",").map(s => s.trim());
      if (k) reqMeas.push({ key: k, label: k, unit: u, min_value: mn ? Number(mn) : null, max_value: mx ? Number(mx) : null, required: true });
    }
    const sensSpec = document.getElementById("catSensorSpec").value.trim();
    const reqSens = [];
    if (sensSpec) {
      const [k, u = "unit", mn, mx] = sensSpec.split(",").map(s => s.trim());
      if (k) reqSens.push({ sensor_key: k, sensor_name: k, sensor_type: k, unit: u, min_acceptable: mn ? Number(mn) : null, max_acceptable: mx ? Number(mx) : null, required: true });
    }
    const deptVal = document.getElementById("catDept").value;
    await api("/categories", {
      method: "POST",
      body: JSON.stringify({
        department_id: deptVal ? Number(deptVal) : null,
        name: document.getElementById("catName").value,
        industry: document.getElementById("catIndustrySelect").value,
        work_type: document.getElementById("catType").value,
        default_asset_name: document.getElementById("catAssetName").value || null,
        work_instructions: document.getElementById("catInstr").value,
        min_acceptable_score: Number(document.getElementById("catMinScore").value || 75),
        required_photos: [
          {evidence_type:"before",label:"Before Photo",min_count:1,required:true},
          {evidence_type:"after",label:"After Photo",min_count:1,required:true}
        ],
        required_measurements: reqMeas,
        required_sensors: reqSens
      })
    });
    alertMsg("Work category created!", true);
    await loadCategories();
  } catch (e) { alertMsg(e.message); }
}

function addDraftChecklistItem() {
  const name = document.getElementById("chkItemName").value.trim();
  if (!name) return alertMsg("Enter checklist item name.");
  const type = document.getElementById("chkItemType").value;
  const exp = document.getElementById("chkItemExp").value.trim();
  const item = { item_order: draftItems.length + 1, item_name: name, item_type: type, is_required: true };
  if (type === "numeric" && exp.includes("..")) {
    const [mn, mx] = exp.split("..");
    item.min_value = Number(mn);
    item.max_value = Number(mx);
  } else if (type === "dropdown" && exp) {
    item.options = exp.split(",").map(s => s.trim()).filter(Boolean);
  } else if (exp) {
    item.expected_result = exp;
  }
  draftItems.push(item);
  document.getElementById("chkItemName").value = "";
  document.getElementById("draftChkItems").innerHTML = draftItems.map(it => `<li>${esc(it.item_name)} (${esc(it.item_type)})</li>`).join("");
}

async function saveChecklist() {
  if (!draftItems.length) return alertMsg("Add at least one checklist item.");
  try {
    await api("/checklists", {
      method: "POST",
      body: JSON.stringify({
        work_category_id: Number(document.getElementById("chkCat").value),
        title: document.getElementById("chkTitle").value || "Inspection Checklist",
        items: draftItems
      })
    });
    draftItems = [];
    document.getElementById("draftChkItems").innerHTML = "";
    document.getElementById("chkTitle").value = "";
    alertMsg("Checklist saved!", true);
  } catch (e) { alertMsg(e.message); }
}

async function loadWorkOrders() {
  const wos = await api("/work-orders");
  document.getElementById("woTableWrap").innerHTML = wos.length
    ? `<table><tr><th>Code</th><th>Title</th><th>Category</th><th>Status</th><th>Tech</th><th>Action</th></tr>` +
      wos.map(w => `<tr><td>${esc(w.work_order_code)}</td><td><b>${esc(w.title)}</b></td><td>${esc(w.work_category_name ?? '')}</td><td><span class="badge">${esc(w.status)}</span></td><td>${esc(w.assigned_technician_name ?? 'Unassigned')}</td><td><button class="btn" onclick="openWo(${w.id})">Open</button></td></tr>`).join("") + `</table>`
    : "No work orders found.";
  document.getElementById("iotWo").innerHTML = `<option value="">None</option>` + wos.map(w => `<option value="${w.id}">${esc(w.work_order_code)} - ${esc(w.title)}</option>`).join("");
}

async function createWorkOrder() {
  try {
    const dVal = document.getElementById("woDept").value;
    const aVal = document.getElementById("woAsset").value;
    const tVal = document.getElementById("woTech").value;
    const sVal = document.getElementById("woSup").value;
    await api("/work-orders", {
      method: "POST",
      body: JSON.stringify({
        work_category_id: Number(document.getElementById("woCategory").value),
        department_id: dVal ? Number(dVal) : null,
        asset_id: aVal ? Number(aVal) : null,
        title: document.getElementById("woTitle").value,
        description: document.getElementById("woDesc").value,
        priority: document.getElementById("woPriority").value,
        assigned_technician_id: tVal ? Number(tVal) : null,
        assigned_supervisor_id: sVal ? Number(sVal) : null
      })
    });
    document.getElementById("woTitle").value = "";
    document.getElementById("woDesc").value = "";
    alertMsg("Work order created!", true);
    await refreshAll();
  } catch (e) { alertMsg(e.message); }
}

async function openWo(id) {
  const [wo, chkData] = await Promise.all([api(`/work-orders/${id}`), api(`/checklists/work-orders/${id}`)]);
  const card = document.getElementById("woDetailCard");
  card.classList.remove("hidden");
  const qs = wo.latest_quality_score;
  const aiHtml = (wo.ai_verification_results || []).map(r =>
    `<li><b>${esc(r.verification_status.toUpperCase())}</b> (Clarity: ${r.clarity_score}, Mode: ${esc(r.analysis_mode)}${r.is_simulated_vision ? ' [SIMULATED]' : ''}) — ${esc(r.recommended_action)}</li>`
  ).join("");

  const allItems = (chkData.checklists || []).flatMap(c => c.items || []);
  const detailMap = {};
  (chkData.evaluation?.items_detail || []).forEach(d => detailMap[d.checklist_item_id] = d);
  const chkHtml = allItems.length ? allItems.map(it => {
    const prev = detailMap[it.id] || {};
    const val = prev.response_value ?? prev.numeric_value ?? "";
    let inp = `<input id="chk_inp_${it.id}" value="${esc(val)}" placeholder="Enter ${esc(it.item_type)}" />`;
    if (it.item_type === "yes_no") {
      inp = `<select id="chk_inp_${it.id}"><option value="">-- Select --</option><option value="yes" ${val==='yes'?'selected':''}>Yes</option><option value="no" ${val==='no'?'selected':''}>No</option></select>`;
    } else if (it.item_type === "pass_fail") {
      inp = `<select id="chk_inp_${it.id}"><option value="">-- Select --</option><option value="pass" ${val==='pass'?'selected':''}>Pass</option><option value="fail" ${val==='fail'?'selected':''}>Fail</option></select>`;
    } else if (it.item_type === "dropdown") {
      inp = `<select id="chk_inp_${it.id}"><option value="">-- Select --</option>${(it.options||[]).map(o => `<option value="${esc(o)}" ${val===o?'selected':''}>${esc(o)}</option>`).join("")}</select>`;
    }
    return `<div class="chk-row"><b>${esc(it.item_name)}</b> (${esc(it.item_type)})${it.unit ? ' ['+esc(it.unit)+']' : ''}${inp}</div>`;
  }).join("") + `<button class="btn teal" onclick="submitWoChecklist(${id}, [${allItems.map(i=>`{id:${i.id},type:'${i.item_type}'}`).join(",")}])">Save Checklist</button>` : "<p>No checklist configured.</p>";

  const reqMeas = wo.measurement_requirements || [];
  const measHtml = reqMeas.length ? reqMeas.map(m =>
    `<div class="chk-row"><label>${esc(m.label)} (${esc(m.unit)}) [${m.min_value ?? '-inf'} .. ${m.max_value ?? '+inf'}]</label><input type="number" step="any" id="meas_${esc(m.key)}" /></div>`
  ).join("") + `<button class="btn" onclick="submitWoMeasurements(${id}, ${esc(JSON.stringify(reqMeas))})">Save Measurements</button>` : "";

  const revControls = (currentUser.role === "admin" || currentUser.role === "supervisor") ? `
    <div style="margin-top:12px;border-top:1px solid var(--border);padding-top:10px;">
      <h4>Supervisor Review Decision</h4>
      <input id="revComment" placeholder="Comments / Rejection reason / Rework corrections" />
      <button class="btn ok" onclick="reviewWo(${id},'approved')">Approve & Complete</button>
      <button class="btn warn" onclick="reviewWo(${id},'rework_required')">Request Rework</button>
      <button class="btn danger" onclick="reviewWo(${id},'rejected')">Reject</button>
    </div>` : "";

  card.innerHTML = `
    <h3>${esc(wo.work_order_code)}: ${esc(wo.title)} <span class="badge">${esc(wo.status)}</span></h3>
    <p><b>Category:</b> ${esc(wo.work_category_name)} (${esc(wo.industry)}) | <b>Round:</b> ${wo.current_round}</p>
    <p><b>Instructions:</b> ${esc(wo.work_instructions || 'N/A')}</p>
    <p><b>Quality Score:</b> ${qs ? (qs.overall_score ?? 'N/A') + ' / 100 — ' + esc(qs.status_label) : 'Not scored yet'}</p>
    <div id="evThumbs_${id}"></div>
    <div class="row">
      <div class="col">
        <h4>Upload Photo Evidence</h4>
        <select id="evType"><option value="before">Before</option><option value="after">After</option><option value="during">During</option></select>
        <input type="file" id="evFile" accept="image/*" />
        <button class="btn teal" onclick="uploadPhoto(${id})">Upload Photo</button>
        <button class="btn" onclick="submitVerify(${id})">Run AI Verification & Score</button>
        <button class="btn ghost" onclick="genPdf(${id})">Generate PDF Report</button>
        <h4 style="margin-top:14px;">Checklist & Measurements</h4>
        ${chkHtml}
        ${measHtml}
      </div>
      <div class="col">
        <h4>AI Verification Findings</h4>
        <ul>${aiHtml || '<li>No AI verification run yet.</li>'}</ul>
        ${qs && (qs.failed_criteria?.length || qs.missing_evidence?.length) ? `
          <h4>Flagged Issues</h4>
          <p><b>Failed:</b> ${esc((qs.failed_criteria||[]).join('; ') || 'None')}</p>
          <p><b>Missing:</b> ${esc((qs.missing_evidence||[]).join('; ') || 'None')}</p>
        ` : ""}
      </div>
    </div>
    ${revControls}
  `;
  loadThumbnails(id, wo.evidence_files || []);
}

async function loadThumbnails(woId, files) {
  const wrap = document.getElementById(`evThumbs_${woId}`);
  if (!wrap || !files.length) return;
  const parts = await Promise.all(files.map(async ef => {
    try {
      const res = await fetch(ef.download_url, { headers: { Authorization: `Bearer ${token}` } });
      const blob = await res.blob();
      const src = URL.createObjectURL(blob);
      return `<div style="display:inline-block;text-align:center;"><img class="ev-thumb" src="${src}" /><br/><small>${esc(ef.evidence_type.toUpperCase())} R${ef.submission_round}</small></div>`;
    } catch { return ""; }
  }));
  wrap.innerHTML = parts.join("");
}

async function submitWoChecklist(woId, items) {
  try {
    const responses = items.map(it => {
      const val = document.getElementById(`chk_inp_${it.id}`).value;
      return it.type === "numeric"
        ? { checklist_item_id: it.id, response_value: val, numeric_value: val ? Number(val) : null }
        : { checklist_item_id: it.id, response_value: val };
    });
    const evalRes = await api(`/checklists/work-orders/${woId}/submit`, { method: "POST", body: JSON.stringify({ responses }) });
    alertMsg(`Checklist saved! Score: ${evalRes.checklist_score ?? 'N/A'}%`, true);
    await openWo(woId);
  } catch (e) { alertMsg(e.message); }
}

async function submitWoMeasurements(woId, reqs) {
  try {
    const measurements = [];
    for (const r of reqs) {
      const v = document.getElementById(`meas_${r.key}`).value;
      if (v !== "") measurements.push({ measurement_key: r.key, label: r.label, unit: r.unit, measured_value: Number(v) });
    }
    if (!measurements.length) return alertMsg("Enter at least one measurement.");
    await api(`/work-orders/${woId}/measurements`, { method: "POST", body: JSON.stringify({ measurements }) });
    alertMsg("Measurements saved!", true);
    await openWo(woId);
  } catch (e) { alertMsg(e.message); }
}

async function uploadPhoto(woId) {
  const f = document.getElementById("evFile").files[0];
  if (!f) return alertMsg("Select an image file first.");
  const fd = new FormData();
  fd.append("evidence_type", document.getElementById("evType").value);
  fd.append("file", f);
  try {
    await api(`/evidence/work-orders/${woId}/upload`, { method: "POST", body: fd });
    alertMsg("Evidence uploaded!", true);
    await openWo(woId);
  } catch (e) { alertMsg(e.message); }
}

async function submitVerify(woId) {
  try {
    const r = await api(`/work-orders/${woId}/submit-for-verification`, { method: "POST" });
    alertMsg(`Verified! Quality Score: ${r.quality_score ?? 'N/A'} (${r.status_label})`, true);
    await refreshAll();
    await openWo(woId);
  } catch (e) { alertMsg(e.message); }
}

async function reviewWo(woId, decision) {
  const txt = document.getElementById("revComment").value.trim();
  try {
    await api(`/quality/work-orders/${woId}/review`, {
      method: "POST",
      body: JSON.stringify({
        decision, comments: txt,
        rejection_reason: decision === "rejected" ? txt : null,
        rework_instructions: decision === "rework_required" ? txt : null,
        mark_completed: true
      })
    });
    alertMsg(`Decision saved: ${decision}`, true);
    await refreshAll();
    await openWo(woId);
  } catch (e) { alertMsg(e.message); }
}

async function genPdf(woId) {
  try {
    const r = await api(`/reports/work-orders/${woId}/generate`, { method: "POST" });
    alertMsg(`PDF generated: ${r.report_code}`, true);
    await loadReports();
  } catch (e) { alertMsg(e.message); }
}

async function loadOrg() {
  const [comp, inds, depts, assets, users] = await Promise.all([
    api("/admin/company"), api("/admin/industries"), api("/admin/departments"), api("/assets"), api("/admin/users")
  ]);
  document.getElementById("compName").value = comp.name || "";
  document.getElementById("compIndustry").value = comp.industry_focus || "";
  document.getElementById("compAddr").value = comp.address || "";
  document.getElementById("compEmail").value = comp.contact_email || "";
  document.getElementById("indList").innerHTML = inds.map(i => `<span class="badge" style="margin:2px;">${esc(i.name)}</span>`).join("");
  document.getElementById("deptList").innerHTML = depts.map(d => `<span class="badge" style="margin:2px;">${esc(d.name)}</span>`).join("");
  document.getElementById("assetList").innerHTML = assets.map(a => `<div><b>${esc(a.asset_code)}</b>: ${esc(a.name)}</div>`).join("");
  document.getElementById("usersList").innerHTML = `<table><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr>` +
    users.map(u => `<tr><td>${esc(u.full_name)}</td><td>${esc(u.email)}</td><td>${esc(u.role)}</td><td>${u.is_active ? 'Active' : 'Disabled'}</td><td><button class="btn ghost" onclick="toggleUserActive(${u.id}, ${!u.is_active})">${u.is_active ? 'Disable' : 'Enable'}</button></td></tr>`).join("") + `</table>`;
}

async function updateCompany() {
  try {
    await api("/admin/company", { method: "PUT", body: JSON.stringify({
      name: document.getElementById("compName").value,
      industry_focus: document.getElementById("compIndustry").value,
      address: document.getElementById("compAddr").value,
      contact_email: document.getElementById("compEmail").value
    })});
    alertMsg("Company info updated!", true);
  } catch (e) { alertMsg(e.message); }
}

async function createIndustry() {
  try {
    await api("/admin/industries", { method: "POST", body: JSON.stringify({ name: document.getElementById("indName").value, description: document.getElementById("indDesc").value }) });
    document.getElementById("indName").value = "";
    alertMsg("Industry added!", true);
    await Promise.all([loadOrg(), loadCategories()]);
  } catch (e) { alertMsg(e.message); }
}

async function createDepartment() {
  try {
    await api("/admin/departments", { method: "POST", body: JSON.stringify({ name: document.getElementById("deptName").value, description: document.getElementById("deptDesc").value }) });
    document.getElementById("deptName").value = "";
    alertMsg("Department created!", true);
    await Promise.all([loadOrg(), loadCategories()]);
  } catch (e) { alertMsg(e.message); }
}

async function createAsset() {
  try {
    await api("/assets", { method: "POST", body: JSON.stringify({ asset_code: document.getElementById("assetCode").value, name: document.getElementById("assetName").value, location: document.getElementById("assetLoc").value }) });
    document.getElementById("assetCode").value = "";
    document.getElementById("assetName").value = "";
    alertMsg("Asset created!", true);
    await Promise.all([loadOrg(), loadCategories()]);
  } catch (e) { alertMsg(e.message); }
}

async function createUser() {
  try {
    await api("/admin/users", { method: "POST", body: JSON.stringify({
      full_name: document.getElementById("usrName").value, email: document.getElementById("usrEmail").value,
      password: document.getElementById("usrPass").value, role: document.getElementById("usrRole").value
    })});
    document.getElementById("usrName").value = "";
    document.getElementById("usrEmail").value = "";
    document.getElementById("usrPass").value = "";
    alertMsg("User created!", true);
    await Promise.all([loadOrg(), loadCategories()]);
  } catch (e) { alertMsg(e.message); }
}

async function toggleUserActive(id, active) {
  try {
    await api(`/admin/users/${id}`, { method: "PUT", body: JSON.stringify({ is_active: active }) });
    await loadOrg();
  } catch (e) { alertMsg(e.message); }
}

async function registerIoT() {
  try {
    const woVal = document.getElementById("iotWo").value;
    const sk = document.getElementById("iotSKey").value.trim();
    const res = await api("/iot/devices/register", { method: "POST", body: JSON.stringify({
      device_uid: document.getElementById("iotUid").value, device_name: document.getElementById("iotName").value,
      device_type: document.getElementById("iotType").value, assigned_work_order_id: woVal ? Number(woVal) : null,
      sensors: sk ? [{ sensor_key: sk, sensor_name: sk, sensor_type: sk, unit: document.getElementById("iotSUnit").value, min_acceptable: Number(document.getElementById("iotSMin").value), max_acceptable: Number(document.getElementById("iotSMax").value), is_required: true }] : []
    })});
    const box = document.getElementById("iotTokenBox");
    box.classList.remove("hidden");
    box.textContent = `Registered ${res.device_uid}! One-time Device Token: ${res.device_token}`;
    await loadIoT();
  } catch (e) { alertMsg(e.message); }
}

async function simulateIoT(deviceId) {
  try {
    const res = await api(`/iot/devices/${deviceId}/simulate-reading`, { method: "POST", body: JSON.stringify({}) });
    alertMsg(`[SIMULATED] Sent ${res.ingested_count} reading(s) from ${res.device_uid}.`, true);
    await loadIoT();
  } catch (e) { alertMsg(e.message); }
}

async function loadIoT() {
  const devs = await api("/iot/devices");
  document.getElementById("iotDevicesList").innerHTML = devs.length
    ? `<table><tr><th>UID</th><th>Name</th><th>Type</th><th>Status</th><th>Work Order</th><th>Latest Values</th><th>Test</th></tr>` +
      devs.map(d => {
        const latest = (d.latest_readings||[]).map(lr => `${esc(lr.sensor_key)}: ${lr.sensor_value} ${esc(lr.unit)}${lr.is_simulated ? ' [SIM]' : ''}`).join(", ") || "None";
        return `<tr><td>${esc(d.device_uid)}</td><td>${esc(d.device_name)}</td><td>${esc(d.device_type)}</td><td><span class="badge">${esc(d.connection_status)}</span></td><td>#${d.assigned_work_order_id ?? '-'}</td><td>${latest}</td><td><button class="btn ghost" onclick="simulateIoT(${d.id})">Simulate Packet</button></td></tr>`;
      }).join("") + `</table>`
    : "No IoT devices registered.";
  const rds = await api("/iot/readings?limit=25");
  document.getElementById("iotReadingsList").innerHTML = rds.length
    ? `<table><tr><th>Time</th><th>Sensor</th><th>Value</th><th>Range</th><th>Source</th></tr>` +
      rds.map(r => `<tr><td>${esc(r.recorded_at)}</td><td>${esc(r.sensor_key)}</td><td>${r.sensor_value} ${esc(r.unit)}</td><td>${r.is_out_of_range ? '<span class="badge err">OUT OF RANGE</span>' : '<span class="badge ok">OK</span>'}</td><td>${r.is_simulated ? 'Simulated' : 'Hardware'}</td></tr>`).join("") + `</table>`
    : "No sensor readings received yet.";
}

async function loadReports() {
  const reps = await api("/reports");
  document.getElementById("reportsList").innerHTML = reps.length
    ? `<table><tr><th>Report Code</th><th>Work Order</th><th>Score</th><th>Decision</th><th>Download</th></tr>` +
      reps.map(r => `<tr><td>${esc(r.report_code)}</td><td>#${r.work_order_id}</td><td>${r.quality_score ?? 'N/A'}</td><td>${esc(r.final_decision)}</td><td><button class="btn" onclick="downloadPdf('${esc(r.download_url)}','${esc(r.report_code)}.pdf')">Download PDF</button></td></tr>`).join("") + `</table>`
    : "No PDF reports generated yet.";
}

async function downloadPdf(url, name) {
  const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
}

if (token) enterApp();
</script>
</body>
</html>
"""
