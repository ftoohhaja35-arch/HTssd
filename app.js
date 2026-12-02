import { SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL } from "./config.js";
import {
  analyzeProject,
  buildOpsModel,
  encodeResourceTag,
  expandTerms,
  isSearchActive,
  parseLooseNumber,
  rankMatches,
  scoreTicket,
  sortTickets,
  stripResourceTag,
} from "./algorithms.js";
import { getLang, initI18n, intlLocale, setLang, t } from "./i18n.js";
import { mountOpsMap } from "./globe.js";
import { initScenes } from "./scenes.js";

const SUPABASE_CDN = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/+esm";
const FILE_LIMIT = 50 * 1024 * 1024;
const BUCKET = "hts-files";
const TICKET_STATUSES = ["open", "in_progress", "waiting", "resolved", "closed"];
const PROJECT_STATUSES = ["planning", "active", "paused", "completed"];
const STATUS_COLOR = {
  open: "#5eead4",
  in_progress: "#67e8f9",
  waiting: "#e4c56a",
  resolved: "#34d399",
  closed: "#94a3b8",
};
const PRIORITY_COLOR = {
  urgent: "#fb7185",
  high: "#fbbf24",
  medium: "#38bdf8",
  low: "#94a3b8",
};
const READY_COLOR = {
  ready: "#34d399",
  steady: "#67e8f9",
  watch: "#e4c56a",
  critical: "#fb7185",
};

const SAMPLE_TICKETS = [
  {
    id: "preview-t1",
    title: "تعذّر تحديث خادم لينكس",
    system: "linux",
    priority: "high",
    status: "open",
    description: "الخادم لا يكمل تحديث الحزم بعد انقطاع قصير في الشبكة.",
    created_at: "2026-11-18T08:00:00Z",
    preview: true,
  },
  {
    id: "preview-t2",
    title: "حساب لا يدخل إلى أودو",
    system: "odoo",
    priority: "medium",
    status: "in_progress",
    description: "مستخدم الموارد البشرية يعيد خطأ في المصادقة بعد إعادة تعيين كلمة المرور.",
    created_at: "2026-11-21T10:30:00Z",
    preview: true,
  },
  {
    id: "preview-t3",
    title: "انقطاع الشبكة في المكتب الميداني",
    system: "network",
    priority: "urgent",
    status: "open",
    description: "المكتب الميداني بلا اتصال منذ الصباح، وتعطّل إرسال التقارير.",
    created_at: "2026-12-02T06:00:00Z",
    preview: true,
  },
  {
    id: "preview-t4",
    title: "Field office VPN drop",
    system: "network",
    priority: "high",
    status: "waiting",
    description: "The field office cannot reach Odoo after the VPN dropped.",
    created_at: "2026-11-28T07:00:00Z",
    preview: true,
  },
];

const SAMPLE_PROJECTS = [
  {
    id: "preview-p1",
    name: "تأهيل مركز صحي",
    organization: "منظمة دولية شريكة",
    status: "active",
    progress: 65,
    notes: "اكتمل توريد التجهيزات، والتدريب الميداني مستمر.\nالميزانية: 180000\nالمستفيدون: 600",
    created_at: "2026-10-02T09:00:00Z",
    updated_at: "2026-11-28T09:00:00Z",
    preview: true,
  },
  {
    id: "preview-p2",
    name: "دعم تشغيل أنظمة الشركاء",
    organization: "جهة مانحة",
    status: "planning",
    progress: 20,
    notes: "بانتظار اعتماد خطة النشر وجدول التدريب.",
    created_at: "2026-11-05T09:00:00Z",
    updated_at: "2026-11-20T09:00:00Z",
    preview: true,
  },
  {
    id: "preview-p3",
    name: "إمداد مياه للقرى",
    organization: "منظمة إغاثة",
    status: "active",
    progress: 15,
    notes: "الميزانية: 12000\nالمستفيدون: 4000\nالعمل متوقف بانتظار المضخات.",
    created_at: "2026-06-01T09:00:00Z",
    updated_at: "2026-07-15T09:00:00Z",
    preview: true,
  },
];

const SAMPLE_FILES = [
  {
    id: "preview-f1",
    file_name: "خطة-الدعم-الفني.pdf",
    size_bytes: 482344,
    notes: "نسخة المراجعة",
    created_at: "2026-11-12T09:00:00Z",
    preview: true,
  },
  {
    id: "preview-f2",
    file_name: "جدول-المشاريع.xlsx",
    size_bytes: 88012,
    notes: "",
    created_at: "2026-11-15T09:00:00Z",
    preview: true,
  },
];

let opsMap = null;

const state = {
  configState: "missing",
  client: null,
  session: null,
  tab: "support",
  authMode: "signin",
  tickets: [],
  projects: [],
  documents: [],
};

const $ = (id) => document.getElementById(id);

function readConfig() {
  const url = String(SUPABASE_URL ?? "").trim();
  const key = String(SUPABASE_PUBLISHABLE_KEY ?? "").trim();
  if (/sb_secret_|service_role/i.test(key)) return "secret";
  if (!url || !key) return "missing";
  if (/YOUR_|<\s*[^>]+>|placeholder|xxxx+|changeme/i.test(`${url}\n${key}`)) return "missing";
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return "missing";
  }
  const local = parsed.hostname === "localhost" || parsed.hostname === "127.0.0.1";
  const allowed = parsed.protocol === "https:" || (parsed.protocol === "http:" && local);
  if (!allowed || key.length < 20) return "missing";
  return "ready";
}

function mode() {
  if (state.configState !== "ready") return "setup";
  return state.session ? "signed-in" : "signed-out";
}

function init() {
  initI18n();
  applyChrome();
  initScenes();
  opsMap = mountOpsMap($("ops-map"));
  state.configState = readConfig();
  bindShell();
  renderSession();
  renderMode();
  renderAuthMode();
  refreshFileLabel();
  $("project-progress-out").textContent = formatNumber($("project-progress").value);
  if (state.configState !== "ready") {
    state.tickets = SAMPLE_TICKETS.map((row) => ({ ...row }));
    state.projects = SAMPLE_PROJECTS.map((row) => ({ ...row }));
    state.documents = SAMPLE_FILES.map((row) => ({ ...row }));
    renderAll();
    return;
  }
  void connect();
}

function bindShell() {
  document.querySelectorAll("[data-tab]").forEach((button) => {
    button.addEventListener("click", () => selectTab(button.dataset.tab));
  });
  document.querySelectorAll("[data-set-lang]").forEach((button) => {
    button.addEventListener("click", () => changeLang(button.dataset.setLang));
  });
  $("lang-more").addEventListener("change", () => {
    if ($("lang-more").value) changeLang($("lang-more").value);
  });

  $("ticket-form").addEventListener("submit", (event) => {
    event.preventDefault();
    void withPending(event.currentTarget.querySelector("[type=submit]"), createTicket);
  });
  $("project-form").addEventListener("submit", (event) => {
    event.preventDefault();
    void withPending(event.currentTarget.querySelector("[type=submit]"), createProject);
  });
  $("file-form").addEventListener("submit", (event) => {
    event.preventDefault();
    void withPending(event.currentTarget.querySelector("[type=submit]"), uploadFile);
  });
  $("ticket-status-filter").addEventListener("change", () => void refreshTickets());
  $("ticket-priority-filter").addEventListener("change", () => void refreshTickets());
  $("ticket-sort").addEventListener("change", () => renderTickets());
  $("project-status-filter").addEventListener("change", () => void refreshProjects());
  $("project-progress").addEventListener("input", () => {
    $("project-progress-out").textContent = formatNumber($("project-progress").value);
  });
  $("file-input").addEventListener("change", refreshFileLabel);
  $("smart-search").addEventListener("input", () => renderAll());
  $("search-summary").addEventListener("click", (event) => {
    const button = event.target.closest("[data-goto]");
    if (!button || button.disabled) return;
    selectTab(button.dataset.goto);
  });

  $("ticket-list").addEventListener("change", (event) => {
    const select = event.target.closest("[data-ticket-status]");
    if (!select) return;
    void updateTicketStatus(select.dataset.ticketStatus, select.value);
  });
  $("project-list").addEventListener("change", (event) => {
    const select = event.target.closest("[data-project-status]");
    if (!select) return;
    void updateProjectStatus(select.dataset.projectStatus, select.value);
  });
  $("ticket-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-delete-ticket]");
    if (!button) return;
    void deleteTicket(button.dataset.deleteTicket);
  });
  $("project-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-delete-project]");
    if (!button) return;
    void deleteProject(button.dataset.deleteProject);
  });
  $("file-list").addEventListener("click", (event) => {
    const download = event.target.closest("[data-download]");
    const remove = event.target.closest("[data-delete-file]");
    if (download) void downloadFile(download.dataset.download, download.dataset.name);
    if (remove) void deleteFile(remove.dataset.deleteFile, remove.dataset.path);
  });

  $("auth-form").addEventListener("submit", (event) => {
    event.preventDefault();
    void submitAuth();
  });
  $("auth-switch").addEventListener("click", () => {
    state.authMode = state.authMode === "signin" ? "signup" : "signin";
    renderAuthMode();
  });
  $("auth-close").addEventListener("click", closeAuth);
  $("auth-setup-close").addEventListener("click", closeAuth);
  $("auth-dialog").addEventListener("click", (event) => {
    if (event.target === $("auth-dialog")) closeAuth();
  });
  $("auth-dialog").addEventListener("close", () => {
    $("auth-error").hidden = true;
  });
  localizeRequired($("ticket-title"), "validation.ticketTitle");
  localizeRequired($("ticket-description"), "validation.ticketDescription");
  localizeRequired($("project-name"), "validation.projectName");
  localizeRequired($("project-organization"), "validation.organization");
  localizeRequired($("file-input"), "validation.file");
  localizeRequired($("auth-email"), "validation.email");
  localizeRequired($("auth-password"), "validation.password");
}

function changeLang(code) {
  setLang(code);
  applyChrome();
  renderSession();
  renderMode();
  renderAuthMode();
  refreshFileLabel();
  $("project-progress-out").textContent = formatNumber($("project-progress").value);
  renderAll();
}

function applyChrome() {
  const description = document.querySelector('meta[name="description"]');
  document.title = t("meta.title");
  if (description) description.setAttribute("content", t("meta.description"));
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    node.setAttribute("placeholder", t(node.dataset.i18nPlaceholder));
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((node) => {
    node.setAttribute("aria-label", t(node.dataset.i18nAria));
  });
  document.querySelectorAll("[data-set-lang]").forEach((button) => {
    button.setAttribute("aria-pressed", button.dataset.setLang === getLang() ? "true" : "false");
  });
  const more = $("lang-more");
  if (more) more.value = getLang() === "ar" || getLang() === "en" ? "" : getLang();
  refreshValidityMessages();
}

function localizeRequired(input, key) {
  input.dataset.validityKey = key;
  const sync = () => {
    if (input.validity.valueMissing || input.validity.tooShort || input.validity.typeMismatch) {
      input.setCustomValidity(t(input.dataset.validityKey));
    } else {
      input.setCustomValidity("");
    }
  };
  input.addEventListener("invalid", sync);
  input.addEventListener("input", sync);
  input.addEventListener("change", sync);
  sync();
}

function refreshValidityMessages() {
  document.querySelectorAll("[data-validity-key]").forEach((input) => {
    if (input.validity.valueMissing || input.validity.tooShort || input.validity.typeMismatch) {
      input.setCustomValidity(t(input.dataset.validityKey));
    } else {
      input.setCustomValidity("");
    }
  });
}

function refreshFileLabel() {
  const file = $("file-input").files && $("file-input").files[0];
  $("file-label").textContent = file ? file.name : t("form.chooseFile");
}

async function connect() {
  try {
    const { createClient } = await import(SUPABASE_CDN);
    state.client = createClient(SUPABASE_URL.trim(), SUPABASE_PUBLISHABLE_KEY.trim(), {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
    });
    clearLiveData();
    state.client.auth.onAuthStateChange((event, session) => {
      state.session = session;
      renderSession();
      renderMode();
      if (!session) {
        clearLiveData();
        return;
      }
      if (event === "INITIAL_SESSION" || event === "SIGNED_IN") {
        void refreshAllLive();
      }
    });
  } catch {
    state.configState = "library";
    state.client = null;
    renderSession();
    renderMode();
    toast(t("toast.libraryFail"), "danger");
  }
}

function selectTab(name) {
  state.tab = name;
  document.querySelectorAll("[data-tab]").forEach((button) => {
    const selected = button.dataset.tab === name;
    button.setAttribute("aria-selected", selected ? "true" : "false");
    button.tabIndex = selected ? 0 : -1;
  });
  document.querySelectorAll("[data-panel]").forEach((panel) => {
    panel.hidden = panel.dataset.panel !== name;
  });
  renderSearchSummary();
  if (mode() === "signed-in") void refreshActive();
}

function renderSession() {
  const bar = $("session-bar");
  bar.replaceChildren();
  if (mode() === "signed-in") {
    const email = state.session.user.email || "—";
    const who = el("div", { class: "who" }, [
      el("span", { class: "avatar", text: email.slice(0, 1).toUpperCase() }),
      el("span", { text: email }),
    ]);
    const button = el("button", { type: "button", class: "btn btn-header", text: t("auth.signOut") });
    button.addEventListener("click", () => void signOut());
    bar.append(who, button);
    return;
  }
  const button = el("button", {
    type: "button",
    class: "btn btn-header",
    text: t("auth.signIn"),
  });
  button.addEventListener("click", openAuth);
  bar.append(button);
}

function renderMode() {
  document.body.dataset.mode = mode();
  const banner = $("setup-banner");
  if (state.configState === "secret") {
    banner.hidden = false;
    banner.querySelector("strong").textContent = t("banner.secret.title");
    banner.querySelector("p").textContent = t("banner.secret.body");
  } else if (state.configState === "library") {
    banner.hidden = false;
    banner.querySelector("strong").textContent = t("banner.library.title");
    banner.querySelector("p").textContent = t("banner.library.body");
  } else if (state.configState === "missing") {
    banner.hidden = false;
    banner.querySelector("strong").textContent = t("banner.setup.title");
    banner.querySelector("p").textContent = "";
    banner.querySelector("p").append(
      el("span", { text: t("banner.setup.before") }),
      " ",
      el("code", { text: "config.js" }),
      el("span", { text: t("banner.setup.middle") }),
      " ",
      el("code", { text: "supabase/schema.sql" }),
      " ",
      el("span", { text: t("banner.setup.after") }),
    );
  } else {
    banner.hidden = true;
  }

  const note = mode() === "signed-in"
    ? t("workspace.note.signedIn")
    : mode() === "signed-out"
      ? t("workspace.note.signedOut")
      : t("workspace.note.setup");
  $("workspace-note").textContent = note;
  document.querySelectorAll("[data-lock-note]").forEach((node) => {
    node.hidden = mode() === "signed-in";
    node.textContent = mode() === "signed-out" ? t("lock.signedOut") : t("lock.setup");
  });
}

function renderAuthMode() {
  const signup = state.authMode === "signup";
  $("auth-title").textContent = signup ? t("auth.signup.title") : t("auth.signin.title");
  $("auth-help").textContent = signup ? t("auth.help.signup") : t("auth.help.signin");
  $("auth-submit").textContent = signup ? t("auth.submit.signup") : t("auth.submit.signin");
  $("auth-switch").textContent = signup ? t("auth.switch.toSignin") : t("auth.switch.toSignup");
  $("auth-password").autocomplete = signup ? "new-password" : "current-password";
}

function openAuth() {
  $("auth-error").hidden = true;
  const setup = state.configState !== "ready";
  $("auth-setup").hidden = !setup;
  $("auth-form").hidden = setup;
  if (!setup) renderAuthMode();
  if (!$("auth-dialog").open) $("auth-dialog").showModal();
}

function closeAuth() {
  if ($("auth-dialog").open) $("auth-dialog").close();
}

async function submitAuth() {
  const email = $("auth-email").value.trim();
  const password = $("auth-password").value;
  const errorNode = $("auth-error");
  errorNode.hidden = true;
  $("auth-submit").disabled = true;
  try {
    const result = state.authMode === "signup"
      ? await state.client.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: window.location.origin + window.location.pathname },
        })
      : await state.client.auth.signInWithPassword({ email, password });
    if (result.error) throw result.error;
    if (state.authMode === "signup" && !result.data.session) {
      state.authMode = "signin";
      renderAuthMode();
      $("auth-help").textContent = t("auth.help.created");
      return;
    }
    const signedUp = state.authMode === "signup";
    state.authMode = "signin";
    closeAuth();
    $("auth-form").reset();
    toast(signedUp ? t("toast.signedUp") : t("toast.signedIn"));
  } catch (error) {
    errorNode.hidden = false;
    errorNode.textContent = humanize(error);
  } finally {
    $("auth-submit").disabled = false;
  }
}

async function signOut() {
  const { error } = await state.client.auth.signOut();
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.signedOut"));
}

function clearLiveData() {
  state.tickets = [];
  state.projects = [];
  state.documents = [];
  renderAll();
}

async function refreshAllLive() {
  await Promise.all([refreshTickets(), refreshProjects(), refreshFiles()]);
}

async function refreshActive() {
  if (state.tab === "support") return refreshTickets();
  if (state.tab === "projects") return refreshProjects();
  return refreshFiles();
}

async function refreshTickets() {
  if (mode() !== "signed-in") {
    renderTickets();
    return;
  }
  const status = $("ticket-status-filter").value;
  const priority = $("ticket-priority-filter").value;
  let query = state.client
    .from("support_tickets")
    .select("id,title,system,description,status,priority,created_at")
    .order("created_at", { ascending: false })
    .limit(100);
  if (status) query = query.eq("status", status);
  if (priority) query = query.eq("priority", priority);
  const { data, error } = await query;
  if (error) {
    toast(humanize(error), "danger");
    return;
  }
  state.tickets = data || [];
  renderTickets();
}

async function refreshProjects() {
  if (mode() !== "signed-in") {
    renderProjects();
    return;
  }
  const status = $("project-status-filter").value;
  let query = state.client
    .from("humanitarian_projects")
    .select("id,name,organization,status,progress,notes,created_at,updated_at")
    .order("created_at", { ascending: false })
    .limit(100);
  if (status) query = query.eq("status", status);
  const { data, error } = await query;
  if (error) {
    toast(humanize(error), "danger");
    return;
  }
  state.projects = data || [];
  renderProjects();
}

async function refreshFiles() {
  if (mode() !== "signed-in") {
    renderFiles();
    return;
  }
  const { data, error } = await state.client
    .from("documents_meta")
    .select("id,file_name,storage_path,content_type,size_bytes,notes,created_at")
    .order("created_at", { ascending: false })
    .limit(100);
  if (error) {
    toast(humanize(error), "danger");
    return;
  }
  state.documents = data || [];
  renderFiles();
}

function renderAll() {
  renderTickets();
  renderProjects();
  renderFiles();
}

function searchRows(rows, blobOf) {
  return rankMatches($("smart-search").value, rows, blobOf);
}

function viewTickets() {
  const status = $("ticket-status-filter").value;
  const priority = $("ticket-priority-filter").value;
  const filtered = state.tickets.filter((row) => {
    if (status && row.status !== status) return false;
    if (priority && row.priority !== priority) return false;
    return true;
  });
  const matched = searchRows(filtered, (row) => expandTerms(
    row.title,
    row.description,
    row.system,
    row.status,
    row.priority,
  ));
  if (isSearchActive($("smart-search").value)) return matched;
  return sortTickets(matched, $("ticket-sort").value);
}

function viewProjects() {
  const status = $("project-status-filter").value;
  const filtered = state.projects.filter((row) => !status || row.status === status);
  return searchRows(filtered, (row) => expandTerms(
    row.name,
    row.organization,
    stripResourceTag(row.notes || ""),
    row.status,
  ));
}

function viewFiles() {
  return searchRows(state.documents, (row) => expandTerms(row.file_name, row.notes));
}

function renderTickets() {
  paintList("ticket-list", "count-tickets", viewTickets(), "empty.tickets", ticketCard);
}

function renderProjects() {
  paintList("project-list", "count-projects", viewProjects(), "empty.projects", projectCard);
}

function renderFiles() {
  paintList("file-list", "count-files", viewFiles(), "empty.files", fileCard);
}

function paintList(listId, countId, rows, emptyKey, card) {
  $(countId).textContent = mode() === "signed-out" ? "—" : formatNumber(rows.length);
  const list = $(listId);
  if (!rows.length) {
    const searching = isSearchActive($("smart-search").value);
    list.replaceChildren(el("div", { class: "card empty", text: t(searching ? "empty.search" : emptyKey) }));
  } else {
    list.replaceChildren(...rows.map(card));
  }
  renderInsights();
  renderSearchSummary();
}

function renderSearchSummary() {
  const box = $("search-summary");
  if (!box) return;
  if (!isSearchActive($("smart-search").value)) {
    box.replaceChildren();
    return;
  }
  const groups = [
    ["support", "search.tickets", countMatches("tickets")],
    ["projects", "search.projects", countMatches("projects")],
    ["files", "search.files", countMatches("files")],
  ];
  box.replaceChildren(...groups.map(([tab, key, count]) => {
    const button = el("button", {
      type: "button",
      class: "jump",
      "data-goto": tab,
      text: `${t(key)} ${formatNumber(count)}`,
    });
    if (!count) button.disabled = true;
    if (state.tab === tab) button.setAttribute("aria-current", "true");
    return button;
  }));
}

function countMatches(kind) {
  if (kind === "tickets") return viewTickets().length;
  if (kind === "projects") return viewProjects().length;
  return viewFiles().length;
}

function renderInsights() {
  const model = buildOpsModel(state);
  const preview = $("ops-preview");
  if (preview) preview.hidden = mode() !== "setup";
  renderThreat(model);
  renderRisk(model);
  renderEvents(model);
  renderHealth(model);
  renderPosture(model);
  renderIncidents(model);
  renderChecks(model);
  renderTraffic(model);
  const note = $("ops-map-note");
  if (note) note.textContent = model.markers.length ? t("ops.map.note") : t("ops.map.empty");
  if (opsMap) opsMap.setMarkers(model.markers);
}

const BAND_COLOR = {
  critical: "#fb7185",
  high: "#fbbf24",
  medium: "#38bdf8",
  low: "#94a3b8",
};

function renderThreat(model) {
  const host = $("ops-threat-body");
  if (!host) return;
  const total = model.openCount;
  const segments = model.bands.map((row) => ({ ...row, color: BAND_COLOR[row.id] }));
  host.replaceChildren(
    el("div", { class: "threat-layout" }, [
      el("div", { class: "gauge" }, [
        donutSvg(segments),
        el("div", { class: "gauge-value" }, [
          el("strong", { class: "mono", text: formatNumber(total) }),
          el("span", { text: total ? t("ops.incidents.label") : t("ops.threat.empty") }),
        ]),
      ]),
      legend(segments, (row) => t(`score.band.${row.id}`)),
    ]),
  );
  host.setAttribute("aria-label", `${t("ops.threat")} ${formatNumber(total)}`);
}

function renderRisk(model) {
  const host = $("ops-risk-body");
  if (!host) return;
  const hasTickets = model.series.some((point) => point.count > 0);
  if (!hasTickets) {
    host.replaceChildren(el("p", { class: "ops-note", text: t("ops.risk.empty") }));
    return;
  }
  host.replaceChildren(trendSvg(model.series.map((point) => point.avgScore), "#67e8f9"), el("p", { class: "ops-note", text: t("ops.risk.caption") }));
}

function renderEvents(model) {
  const host = $("ops-events-body");
  if (!host) return;
  if (!model.events.length) {
    host.replaceChildren(el("p", { class: "ops-note", text: t("ops.events.empty") }));
    return;
  }
  const list = el("ul", { class: "event-list" });
  model.events.forEach((row) => {
    list.append(el("li", {}, [
      el("span", { class: "event-score", text: formatNumber(row.score) }),
      el("strong", { text: row.ticket.title || "" }),
      el("span", { text: formatDate(row.ticket.created_at) }),
    ]));
  });
  host.replaceChildren(list);
}

function renderHealth(model) {
  const host = $("ops-health-body");
  if (!host) return;
  const domains = [
    ["network", "ops.health.network"],
    ["endpoint", "ops.health.endpoint"],
    ["apps", "ops.health.apps"],
    ["data", "ops.health.data"],
  ];
  host.replaceChildren(el("div", { class: "health-grid" }, domains.map(([id, key]) => {
    const domain = model.health[id];
    const value = domain.score == null ? "—" : formatNumber(domain.score);
    return el("div", { class: "mini-gauge" }, [
      gaugeSvg(domain.score == null ? 0 : domain.score, domain.score == null ? "rgba(255,255,255,0.2)" : "#67e8f9"),
      el("strong", { text: value }),
      el("span", { text: t(key) }),
      el("span", { text: domain.score == null ? t("ops.health.empty") : "" }),
    ]);
  })));
}

function renderPosture(model) {
  const host = $("kpi-readiness");
  if (!host) return;
  const readiness = model.insights.readiness;
  if (readiness.index == null) {
    host.replaceChildren(
      el("p", { class: "incident-count", text: "—" }),
      el("p", { class: "ops-note", text: t("kpi.noRecords") }),
    );
    host.setAttribute("aria-label", t("ops.posture"));
    return;
  }
  const color = READY_COLOR[readiness.band] || READY_COLOR.steady;
  host.replaceChildren(
    el("div", { class: "posture-layout" }, [
      shieldSvg(),
      el("div", { class: "gauge" }, [
        gaugeSvg(readiness.index, color),
        el("div", { class: "gauge-value" }, [
          el("strong", { text: formatNumber(readiness.index) }),
          el("span", { text: t(`kpi.band.${readiness.band}`) }),
        ]),
      ]),
    ]),
    el("ul", { class: "factor-list" }, [
      factor(t("kpi.open"), state.tickets.length ? formatNumber(readiness.ticketScore) : "—"),
      factor(t("kpi.completion"), state.projects.length ? formatNumber(model.insights.averageProgress, 0) : "—"),
      factor(t("kpi.storage"), state.documents.length ? formatBytes(model.insights.storage.totalBytes) : "—"),
      factor(t("kpi.breaches"), state.tickets.length ? formatNumber(readiness.breachCount) : "—"),
    ]),
  );
  host.setAttribute("aria-label", `${t("ops.posture")} ${formatNumber(readiness.index)}`);
}

function renderIncidents(model) {
  const host = $("ops-incidents-body");
  if (!host) return;
  host.replaceChildren(
    el("div", { class: "stat-line" }, [
      el("strong", { class: "incident-count", text: formatNumber(model.openCount) }),
      el("span", { text: t("ops.incidents.label") }),
    ]),
    sparkSvg(model.series.map((point) => point.count)),
  );
}

function renderChecks(model) {
  const host = $("ops-compliance-body");
  if (!host) return;
  host.replaceChildren(el("ul", { class: "check-list" }, model.checks.map((check) => el("li", {}, [
    el("span", { text: t(`ops.check.${check.id}`) }),
    el("b", { class: "check-value", text: check.value == null ? "—" : `${formatNumber(check.value)}%` }),
  ]))));
}

function renderTraffic(model) {
  const host = $("ops-traffic-body");
  if (!host) return;
  const max = Math.max(1, ...model.bySystem.map((row) => row.count));
  const total = model.bySystem.reduce((sum, row) => sum + row.count, 0);
  const rows = model.bySystem.map((row) => {
    const track = el("div", { class: "traffic-track" }, [el("i")]);
    track.firstChild.style.width = `${(row.count / max) * 100}%`;
    return el("div", { class: "traffic-row" }, [
      el("span", { text: t(`system.${row.id}`) }),
      track,
      el("b", { class: "mono", text: formatNumber(row.count) }),
    ]);
  });
  host.replaceChildren(...rows);
  if (!total) host.append(el("p", { class: "ops-note", text: t("ops.traffic.empty") }));
}

function trendSvg(values, color) {
  const svg = svgEl("svg", { viewBox: "0 0 240 72", class: "trend", "aria-hidden": "true" });
  const max = Math.max(100, ...values);
  const step = values.length > 1 ? 220 / (values.length - 1) : 0;
  const points = values.map((value, index) => `${10 + index * step},${62 - (value / max) * 50}`).join(" ");
  svg.append(svgEl("polyline", { points, fill: "none", stroke: color, "stroke-width": "2" }));
  return svg;
}

function sparkSvg(values) {
  const svg = svgEl("svg", { viewBox: "0 0 240 48", class: "spark", "aria-hidden": "true" });
  const max = Math.max(1, ...values);
  const step = values.length > 1 ? 220 / (values.length - 1) : 0;
  const points = values.map((value, index) => `${10 + index * step},${40 - (value / max) * 30}`).join(" ");
  svg.append(svgEl("polyline", { points, fill: "none", stroke: "#7ef0f8", "stroke-width": "2" }));
  return svg;
}

function shieldSvg() {
  const svg = svgEl("svg", { viewBox: "0 0 64 64", class: "shield", "aria-hidden": "true" });
  svg.append(svgEl("path", {
    d: "M32 6 54 16v16c0 14-9 22-22 26C19 54 10 46 10 32V16L32 6z",
    fill: "rgba(8, 40, 52, 0.85)",
    stroke: "#7ef0f8",
    "stroke-width": "2",
  }));
  return svg;
}

function ticketCard(row) {
  const scored = scoreTicket(row);
  const status = el("select", { "data-ticket-status": row.id, "aria-label": t("action.ticketStatus") });
  fillSelect(status, TICKET_STATUSES, "status", row.status);
  const remove = el("button", {
    type: "button",
    class: "btn btn-danger",
    text: t("action.delete"),
    "data-delete-ticket": row.id,
  });
  const head = [el("h3", { text: row.title })];
  if (row.preview) head.push(el("span", { class: "badge badge-preview", text: t("badge.preview") }));
  const score = badge(
    `${t("score.smart")} ${formatNumber(scored.score)} · ${t(`score.band.${scored.band}`)}`,
    `badge-score badge-score-${scored.band}`,
  );
  score.title = t("score.detail", scored.parts);
  const meta = [
    badge(t(`system.${row.system}`), ""),
    badge(t(`status.${row.status}`), `badge-${row.status}`),
    badge(t(`priority.${row.priority}`), `badge-${row.priority}`),
    score,
  ];
  if (scored.breached) meta.push(badge(t("score.breach"), "badge-breach"));
  meta.push(el("span", { text: formatDate(row.created_at) }));
  return el("article", { class: "card item" }, [
    el("div", { class: "item-top" }, head),
    el("div", { class: "meta" }, meta),
    el("p", { text: row.description || "" }),
    el("div", { class: "item-actions" }, [status, remove]),
  ]);
}

function projectCard(row) {
  const progress = Math.max(0, Math.min(100, Number(row.progress) || 0));
  const analysis = analyzeProject(row);
  const tone = analysis.health >= 75 ? "good" : analysis.health >= 50 ? "mid" : "bad";
  const status = el("select", { "data-project-status": row.id, "aria-label": t("action.projectStatus") });
  fillSelect(status, PROJECT_STATUSES, "projectStatus", row.status);
  const bar = el("div", { class: tone === "good" ? "bar" : `bar bar-${tone}` }, [el("span")]);
  bar.firstChild.style.width = `${progress}%`;
  const head = [el("h3", { text: row.name })];
  if (row.preview) head.push(el("span", { class: "badge badge-preview", text: t("badge.preview") }));
  const notes = stripResourceTag(row.notes || "");
  const children = [
    el("div", { class: "item-top" }, head),
    el("div", { class: "meta" }, [
      el("span", { text: row.organization }),
      badge(t(`projectStatus.${row.status}`), `badge-${row.status}`),
      badge(`${formatNumber(progress)}%`, ""),
      badge(`${t("health.label")} ${formatNumber(analysis.health)}`, `badge-health-${tone}`),
      badge(t(`risk.${analysis.riskBand}`), `badge-score badge-score-${analysis.riskBand === "high" ? "critical" : analysis.riskBand === "medium" ? "high" : "low"}`),
      el("span", { text: t("health.expected", { value: formatNumber(analysis.expected) }) }),
      el("span", { text: formatDate(row.created_at) }),
    ]),
    bar,
  ];
  if (notes) children.push(el("p", { text: notes }));
  const recs = el("ul", { class: "recs" });
  analysis.recommendations.slice(0, 3).forEach((code) => {
    recs.append(el("li", { text: t(`rec.${code}`) }));
  });
  children.push(recs);
  children.push(el("div", { class: "item-actions" }, [
    status,
    el("button", {
      type: "button",
      class: "btn btn-danger",
      text: t("action.delete"),
      "data-delete-project": row.id,
    }),
  ]));
  return el("article", { class: "card item" }, children);
}

function fileCard(row) {
  const head = [el("h3", { text: row.file_name })];
  if (row.preview) head.push(el("span", { class: "badge badge-preview", text: t("badge.preview") }));
  const body = [
    el("div", { class: "item-top" }, head),
    el("div", { class: "meta" }, [
      el("span", { text: formatBytes(row.size_bytes) }),
      el("span", { text: formatDate(row.created_at) }),
    ]),
  ];
  if (row.notes) body.push(el("p", { text: row.notes }));
  return el("article", { class: "card item" }, [
    ...body,
    el("div", { class: "item-actions" }, [
      el("button", {
        type: "button",
        class: "btn btn-ghost",
        text: t("action.download"),
        "data-download": row.id,
        "data-name": row.file_name,
      }),
      el("button", {
        type: "button",
        class: "btn btn-danger",
        text: t("action.delete"),
        "data-delete-file": row.id,
        "data-path": row.storage_path || "",
      }),
    ]),
  ]);
}

function fillSelect(select, values, group, current) {
  values.forEach((value) => {
    const option = el("option", { value, text: t(`${group}.${value}`) });
    if (value === current) option.selected = true;
    select.append(option);
  });
}

function badge(text, extra) {
  return el("span", { class: `badge ${extra}`.trim(), text });
}

function factor(label, value) {
  return el("li", {}, [el("span", { text: label }), el("b", { text: value })]);
}

function legend(segments, labelOf) {
  return el("ul", { class: "legend" }, segments.map((row) => {
    const swatch = el("i", { class: "swatch" });
    swatch.style.background = row.color;
    return el("li", {}, [
      swatch,
      el("span", { text: labelOf(row) }),
      el("b", { text: formatNumber(row.count) }),
    ]);
  }));
}

async function createTicket() {
  if (!guardWrite()) return;
  const payload = {
    title: $("ticket-title").value.trim(),
    system: $("ticket-system").value,
    priority: $("ticket-priority").value,
    description: $("ticket-description").value.trim(),
    status: "open",
  };
  if (!payload.title || !payload.description) return;
  if (mode() === "setup") {
    state.tickets.unshift({
      ...payload,
      id: `preview-${Date.now()}`,
      created_at: new Date().toISOString(),
      preview: true,
    });
    $("ticket-form").reset();
    renderTickets();
    toast(t("toast.previewTicket"));
    return;
  }
  const { error } = await state.client.from("support_tickets").insert({
    ...payload,
    owner_id: state.session.user.id,
  });
  if (error) {
    toast(humanize(error), "danger");
    return;
  }
  $("ticket-form").reset();
  toast(t("toast.savedTicket"));
  await refreshTickets();
}

async function updateTicketStatus(id, status) {
  if (!guardWrite()) {
    renderTickets();
    return;
  }
  if (!TICKET_STATUSES.includes(status)) return;
  if (mode() === "setup") {
    const row = state.tickets.find((item) => String(item.id) === String(id));
    if (row) row.status = status;
    renderTickets();
    toast(t("toast.previewStatus"));
    return;
  }
  const { error } = await state.client.from("support_tickets").update({ status }).eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.updatedTicket"));
  await refreshTickets();
}

async function deleteTicket(id) {
  if (!guardWrite()) return;
  if (!window.confirm(t("confirm.deleteTicket"))) return;
  if (mode() === "setup") {
    state.tickets = state.tickets.filter((item) => String(item.id) !== String(id));
    renderTickets();
    toast(t("toast.previewDeleteTicket"));
    return;
  }
  const { error } = await state.client.from("support_tickets").delete().eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.deletedTicket"));
  await refreshTickets();
}

async function createProject() {
  if (!guardWrite()) return;
  const payload = {
    name: $("project-name").value.trim(),
    organization: $("project-organization").value.trim(),
    status: $("project-status").value,
    progress: Number($("project-progress").value),
    notes: encodeResourceTag(
      $("project-notes").value.trim(),
      parseLooseNumber($("project-budget").value),
      parseLooseNumber($("project-beneficiaries").value),
    ),
  };
  if (!payload.name || !payload.organization) return;
  if (mode() === "setup") {
    state.projects.unshift({
      ...payload,
      id: `preview-${Date.now()}`,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      preview: true,
    });
    $("project-form").reset();
    $("project-progress-out").textContent = formatNumber(0);
    renderProjects();
    toast(t("toast.previewProject"));
    return;
  }
  const { error } = await state.client.from("humanitarian_projects").insert({
    ...payload,
    owner_id: state.session.user.id,
  });
  if (error) {
    toast(humanize(error), "danger");
    return;
  }
  $("project-form").reset();
  $("project-progress-out").textContent = formatNumber(0);
  toast(t("toast.savedProject"));
  await refreshProjects();
}

async function updateProjectStatus(id, status) {
  if (!guardWrite()) {
    renderProjects();
    return;
  }
  if (!PROJECT_STATUSES.includes(status)) return;
  if (mode() === "setup") {
    const row = state.projects.find((item) => String(item.id) === String(id));
    if (row) {
      row.status = status;
      row.updated_at = new Date().toISOString();
    }
    renderProjects();
    toast(t("toast.previewStatus"));
    return;
  }
  const { error } = await state.client.from("humanitarian_projects").update({ status }).eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.updatedProject"));
  await refreshProjects();
}

async function deleteProject(id) {
  if (!guardWrite()) return;
  if (!window.confirm(t("confirm.deleteProject"))) return;
  if (mode() === "setup") {
    state.projects = state.projects.filter((item) => String(item.id) !== String(id));
    renderProjects();
    toast(t("toast.previewDeleteProject"));
    return;
  }
  const { error } = await state.client.from("humanitarian_projects").delete().eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.deletedProject"));
  await refreshProjects();
}

async function uploadFile() {
  if (!guardWrite()) return;
  const file = $("file-input").files && $("file-input").files[0];
  if (!file) return;
  if (file.size > FILE_LIMIT) {
    toast(t("toast.fileTooBig"), "danger");
    return;
  }
  const notes = $("file-notes").value.trim();
  if (mode() === "setup") {
    state.documents.unshift({
      id: `preview-${Date.now()}`,
      file_name: file.name,
      size_bytes: file.size,
      notes,
      created_at: new Date().toISOString(),
      preview: true,
    });
    $("file-form").reset();
    refreshFileLabel();
    renderFiles();
    toast(t("toast.previewFile"));
    return;
  }
  const path = `${state.session.user.id}/${Date.now()}-${safeName(file.name)}`;
  const upload = await state.client.storage.from(BUCKET).upload(path, file, {
    contentType: file.type || "application/octet-stream",
    upsert: false,
  });
  if (upload.error) {
    toast(humanize(upload.error), "danger");
    return;
  }
  const inserted = await state.client.from("documents_meta").insert({
    owner_id: state.session.user.id,
    file_name: file.name,
    storage_path: path,
    content_type: file.type || "application/octet-stream",
    size_bytes: file.size,
    notes,
  });
  if (inserted.error) {
    await state.client.storage.from(BUCKET).remove([path]);
    toast(humanize(inserted.error), "danger");
    return;
  }
  $("file-form").reset();
  refreshFileLabel();
  toast(t("toast.uploadedFile"));
  await refreshFiles();
}

async function downloadFile(id, name) {
  const row = state.documents.find((item) => String(item.id) === String(id));
  if (!row || row.preview || mode() !== "signed-in") {
    toast(mode() === "signed-in" ? t("toast.fileMissing") : t("toast.needAuthDownload"));
    return;
  }
  const { data, error } = await state.client.storage.from(BUCKET).download(row.storage_path);
  if (error || !data) {
    toast(humanize(error || new Error("download")), "danger");
    return;
  }
  const url = URL.createObjectURL(data);
  const link = document.createElement("a");
  link.href = url;
  link.download = name || row.file_name;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function deleteFile(id, path) {
  if (!guardWrite()) return;
  if (!window.confirm(t("confirm.deleteFile"))) return;
  if (mode() === "setup") {
    state.documents = state.documents.filter((item) => String(item.id) !== String(id));
    renderFiles();
    toast(t("toast.previewDeleteFile"));
    return;
  }
  if (path) {
    const removed = await state.client.storage.from(BUCKET).remove([path]);
    if (removed.error) {
      toast(humanize(removed.error), "danger");
      return;
    }
  }
  const { error } = await state.client.from("documents_meta").delete().eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast(t("toast.deletedFile"));
  await refreshFiles();
}

async function withPending(button, action) {
  if (!button || button.disabled) return;
  button.disabled = true;
  try {
    await action();
  } finally {
    button.disabled = false;
  }
}

function guardWrite() {
  if (mode() === "signed-out") {
    openAuth();
    return false;
  }
  return true;
}

function humanize(error) {
  const message = String(error?.message || error || "");
  if (/invalid login credentials/i.test(message)) return t("error.credentials");
  if (/email not confirmed/i.test(message)) return t("error.confirmEmail");
  if (/already registered|already been registered/i.test(message)) return t("error.registered");
  if (/password/i.test(message) && /at least|weak|short/i.test(message)) return t("error.password");
  if (/permission denied|42501|row-level security|rls/i.test(message)) return t("error.rls");
  if (/bucket|not found/i.test(message)) return t("error.bucket");
  if (/failed to fetch|network|load failed|unexpected token/i.test(message)) return t("error.network");
  return t("error.generic");
}

function toast(message, tone) {
  const node = el("div", { class: tone === "danger" ? "toast toast-danger" : "toast", text: message });
  $("toasts").append(node);
  window.setTimeout(() => node.remove(), 4200);
}

function formatNumber(value, digits = 0) {
  return new Intl.NumberFormat(intlLocale(), {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(Number(value) || 0);
}

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(intlLocale(), { dateStyle: "medium" }).format(date);
}

function formatBytes(bytes) {
  const size = Number(bytes) || 0;
  if (size < 1024) return `${formatNumber(size)} ${t("unit.bytes")}`;
  if (size < 1024 * 1024) return `${formatNumber(size / 1024, 1)} ${t("unit.kb")}`;
  if (size < 1024 * 1024 * 1024) return `${formatNumber(size / (1024 * 1024), 1)} ${t("unit.mb")}`;
  return `${formatNumber(size / (1024 * 1024 * 1024), 2)} ${t("unit.gb")}`;
}

function safeName(name) {
  const cleaned = name
    .normalize("NFKC")
    .replace(/[^\p{L}\p{N}._-]+/gu, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 80);
  return cleaned || "file";
}

function svgEl(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
  return node;
}

function gaugeSvg(percent, color) {
  const radius = 46;
  const circ = 2 * Math.PI * radius;
  const length = (Math.max(0, Math.min(100, percent)) / 100) * circ;
  const svg = svgEl("svg", { viewBox: "0 0 120 120", class: "gauge-svg", "aria-hidden": "true" });
  svg.append(
    svgEl("circle", { cx: "60", cy: "60", r: radius, fill: "none", stroke: "rgba(255,255,255,0.12)", "stroke-width": "10" }),
    svgEl("circle", {
      cx: "60",
      cy: "60",
      r: radius,
      fill: "none",
      stroke: color,
      "stroke-width": "10",
      "stroke-linecap": "round",
      "stroke-dasharray": `${length} ${Math.max(0, circ - length)}`,
      transform: "rotate(-90 60 60)",
    }),
  );
  return svg;
}

function donutSvg(segments) {
  const svg = svgEl("svg", { viewBox: "0 0 120 120", class: "chart-donut", "aria-hidden": "true" });
  const radius = 42;
  const circ = 2 * Math.PI * radius;
  const total = segments.reduce((sum, row) => sum + row.count, 0);
  svg.append(svgEl("circle", {
    cx: "60",
    cy: "60",
    r: radius,
    fill: "none",
    stroke: "rgba(255,255,255,0.1)",
    "stroke-width": "12",
  }));
  if (!total) return svg;
  let offset = 0;
  segments.forEach((row) => {
    if (!row.count) return;
    const length = (row.count / total) * circ;
    svg.append(svgEl("circle", {
      cx: "60",
      cy: "60",
      r: radius,
      fill: "none",
      stroke: row.color,
      "stroke-width": "12",
      "stroke-dasharray": `${length} ${Math.max(0, circ - length)}`,
      "stroke-dashoffset": String(-offset),
      transform: "rotate(-90 60 60)",
    }));
    offset += length;
  });
  return svg;
}

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  Object.entries(attrs).forEach(([key, value]) => {
    if (value == null || value === false) return;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key === "selected" && value) node.selected = true;
    else node.setAttribute(key, value === true ? "" : String(value));
  });
  children.forEach((child) => node.append(child));
  return node;
}

init();
