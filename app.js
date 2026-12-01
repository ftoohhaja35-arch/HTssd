import { SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL } from "./config.js";

const SUPABASE_CDN = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/+esm";
const FILE_LIMIT = 50 * 1024 * 1024;
const BUCKET = "hts-files";

const SYSTEMS = {
  linux: "لينكس",
  windows: "ويندوز",
  odoo: "أودو",
  network: "الشبكات",
  other: "أخرى",
};

const TICKET_STATUS = {
  open: "مفتوحة",
  in_progress: "قيد المعالجة",
  waiting: "بانتظار",
  resolved: "تم الحل",
  closed: "مغلقة",
};

const PRIORITY = {
  low: "منخفضة",
  medium: "متوسطة",
  high: "عالية",
  urgent: "عاجلة",
};

const PROJECT_STATUS = {
  planning: "تخطيط",
  active: "نشط",
  paused: "متوقف",
  completed: "مكتمل",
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
];

const SAMPLE_PROJECTS = [
  {
    id: "preview-p1",
    name: "تأهيل مركز صحي",
    organization: "منظمة دولية شريكة",
    status: "active",
    progress: 65,
    notes: "اكتمل توريد التجهيزات، والتدريب الميداني مستمر.",
    created_at: "2026-10-02T09:00:00Z",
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
  state.configState = readConfig();
  bindShell();
  renderSession();
  renderMode();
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
  $("project-status-filter").addEventListener("change", () => void refreshProjects());
  $("project-progress").addEventListener("input", () => {
    $("project-progress-out").textContent = $("project-progress").value;
  });
  $("file-input").addEventListener("change", () => {
    const file = $("file-input").files && $("file-input").files[0];
    $("file-label").textContent = file ? file.name : "اختيار ملف";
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
  localizeRequired($("ticket-title"), "أدخل عنوان التذكرة.");
  localizeRequired($("ticket-description"), "أدخل وصف التذكرة.");
  localizeRequired($("project-name"), "أدخل اسم المشروع.");
  localizeRequired($("project-organization"), "أدخل المنظمة أو الجهة المانحة.");
  localizeRequired($("file-input"), "اختر ملفًا للرفع.");
  localizeRequired($("auth-email"), "أدخل بريدًا إلكترونيًا صالحًا.");
  localizeRequired($("auth-password"), "أدخل كلمة مرور من ٦ أحرف على الأقل.");
}

function localizeRequired(input, message) {
  const sync = () => {
    if (input.validity.valueMissing || input.validity.tooShort || input.validity.typeMismatch) {
      input.setCustomValidity(message);
    } else {
      input.setCustomValidity("");
    }
  };
  input.addEventListener("invalid", sync);
  input.addEventListener("input", sync);
  input.addEventListener("change", sync);
  sync();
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
    toast("تعذّر تحميل مكتبة Supabase. تحقق من الاتصال ثم أعد تحميل الصفحة.", "danger");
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
  if (mode() === "signed-in") void refreshActive();
}

function renderSession() {
  const bar = $("session-bar");
  bar.replaceChildren();
  if (mode() === "signed-in") {
    const email = state.session.user.email || "مستخدم";
    const who = el("div", { class: "who" }, [
      el("span", { class: "avatar", text: email.slice(0, 1).toUpperCase() }),
      el("span", { text: email }),
    ]);
    const button = el("button", { type: "button", class: "btn btn-header", text: "خروج" });
    button.addEventListener("click", () => void signOut());
    bar.append(who, button);
    return;
  }
  const button = el("button", {
    type: "button",
    class: "btn btn-header",
    text: "دخول",
  });
  button.addEventListener("click", openAuth);
  bar.append(button);
}

function renderMode() {
  document.body.dataset.mode = mode();
  const banner = $("setup-banner");
  if (state.configState === "secret") {
    banner.hidden = false;
    banner.querySelector("strong").textContent = "المفتاح السري غير مقبول في الموقع";
    banner.querySelector("p").textContent =
      "استبدل القيمة في config.js بالمفتاح القابل للنشر. لا تضع service_role ولا مفتاح sb_secret في صفحة عامة.";
  } else if (state.configState === "library") {
    banner.hidden = false;
    banner.querySelector("strong").textContent = "تعذّر الاتصال بمكتبة Supabase";
    banner.querySelector("p").textContent =
      "تعذّر تحميل @supabase/supabase-js. أعد تحميل الصفحة عندما يكون الاتصال متاحًا.";
  } else if (state.configState === "missing") {
    banner.hidden = false;
  } else {
    banner.hidden = true;
  }

  const note = mode() === "signed-in"
    ? "السجلات أدناه خاصة بحسابك في Supabase."
    : mode() === "signed-out"
      ? "سجّل الدخول لعرض سجلاتك وإنشاء تذاكر ومشاريع وملفات."
      : "البيانات الظاهرة معاينة للشكل فقط، ولن تُحفظ حتى يكتمل الإعداد.";
  $("workspace-note").textContent = note;
  document.querySelectorAll("[data-lock-note]").forEach((node) => {
    node.hidden = mode() === "signed-in";
    node.textContent = mode() === "signed-out"
      ? "سجّل الدخول لحفظ هذه البيانات."
      : "يمكنك تجربة النموذج محليًا. الحفظ الفعلي يبدأ بعد إعداد Supabase وتسجيل الدخول.";
  });
}

function renderAuthMode() {
  const signup = state.authMode === "signup";
  $("auth-title").textContent = signup ? "إنشاء حساب" : "دخول النظام";
  $("auth-help").textContent = signup
    ? "أنشئ حسابًا بالبريد وكلمة المرور. قد يطلب المشروع تأكيد البريد قبل الدخول."
    : "أدخل البريد وكلمة المرور للدخول إلى مساحة العمل.";
  $("auth-submit").textContent = signup ? "إنشاء الحساب" : "دخول";
  $("auth-switch").textContent = signup ? "لدي حساب" : "إنشاء حساب";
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
      $("auth-help").textContent = "تم إنشاء الحساب. إذا كان تأكيد البريد مفعّلًا، افتح الرسالة ثم سجّل الدخول.";
      return;
    }
    const signedUp = state.authMode === "signup";
    state.authMode = "signin";
    closeAuth();
    $("auth-form").reset();
    toast(signedUp ? "تم إنشاء الحساب والدخول." : "تم تسجيل الدخول.");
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
  else toast("تم تسجيل الخروج.");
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
    .select("id,name,organization,status,progress,notes,created_at")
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

function visibleTickets() {
  const status = $("ticket-status-filter").value;
  const priority = $("ticket-priority-filter").value;
  return state.tickets.filter((row) => {
    if (status && row.status !== status) return false;
    if (priority && row.priority !== priority) return false;
    return true;
  });
}

function visibleProjects() {
  const status = $("project-status-filter").value;
  return state.projects.filter((row) => !status || row.status === status);
}

function renderTickets() {
  const rows = mode() === "signed-in" ? state.tickets : visibleTickets();
  const list = $("ticket-list");
  $("count-tickets").textContent = mode() === "signed-out" ? "—" : String(rows.length);
  if (!rows.length) {
    list.replaceChildren(el("div", { class: "card empty", text: "لا توجد تذاكر مطابقة." }));
    return;
  }
  list.replaceChildren(...rows.map(ticketCard));
}

function renderProjects() {
  const rows = mode() === "signed-in" ? state.projects : visibleProjects();
  const list = $("project-list");
  $("count-projects").textContent = mode() === "signed-out" ? "—" : String(rows.length);
  if (!rows.length) {
    list.replaceChildren(el("div", { class: "card empty", text: "لا توجد مشاريع مطابقة." }));
    return;
  }
  list.replaceChildren(...rows.map(projectCard));
}

function renderFiles() {
  const list = $("file-list");
  $("count-files").textContent = mode() === "signed-out" ? "—" : String(state.documents.length);
  if (!state.documents.length) {
    list.replaceChildren(el("div", { class: "card empty", text: "لا توجد ملفات بعد." }));
    return;
  }
  list.replaceChildren(...state.documents.map(fileCard));
}

function ticketCard(row) {
  const status = el("select", { "data-ticket-status": row.id, "aria-label": "تغيير حالة التذكرة" });
  Object.entries(TICKET_STATUS).forEach(([value, label]) => {
    const option = el("option", { value, text: label });
    if (value === row.status) option.selected = true;
    status.append(option);
  });
  const remove = el("button", {
    type: "button",
    class: "btn btn-danger",
    text: "حذف",
    "data-delete-ticket": row.id,
  });
  const head = [el("h3", { text: row.title })];
  if (row.preview) head.push(el("span", { class: "badge badge-preview", text: "معاينة" }));
  return el("article", { class: "card item" }, [
    el("div", { class: "item-top" }, head),
    el("div", { class: "meta" }, [
      badge(SYSTEMS[row.system] || row.system, ""),
      badge(TICKET_STATUS[row.status] || row.status, `badge-${row.status}`),
      badge(PRIORITY[row.priority] || row.priority, `badge-${row.priority}`),
      el("span", { text: formatDate(row.created_at) }),
    ]),
    el("p", { text: row.description || "" }),
    el("div", { class: "item-actions" }, [status, remove]),
  ]);
}

function projectCard(row) {
  const progress = Math.max(0, Math.min(100, Number(row.progress) || 0));
  const status = el("select", { "data-project-status": row.id, "aria-label": "تغيير حالة المشروع" });
  Object.entries(PROJECT_STATUS).forEach(([value, label]) => {
    const option = el("option", { value, text: label });
    if (value === row.status) option.selected = true;
    status.append(option);
  });
  const bar = el("div", { class: "bar" }, [el("span")]);
  bar.firstChild.style.width = `${progress}%`;
  const head = [el("h3", { text: row.name })];
  head.push(el("span", {
    class: row.preview ? "badge badge-preview" : "badge",
    text: row.preview ? "معاينة" : `${progress}%`,
  }));
  return el("article", { class: "card item" }, [
    el("div", { class: "item-top" }, head),
    el("div", { class: "meta" }, [
      el("span", { text: row.organization }),
      badge(PROJECT_STATUS[row.status] || row.status, `badge-${row.status}`),
      el("span", { text: formatDate(row.created_at) }),
    ]),
    bar,
    el("p", { text: row.notes || "" }),
    el("div", { class: "item-actions" }, [
      status,
      el("button", {
        type: "button",
        class: "btn btn-danger",
        text: "حذف",
        "data-delete-project": row.id,
      }),
    ]),
  ]);
}

function fileCard(row) {
  const head = [el("h3", { text: row.file_name })];
  if (row.preview) head.push(el("span", { class: "badge badge-preview", text: "معاينة" }));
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
        text: "تنزيل",
        "data-download": row.id,
        "data-name": row.file_name,
      }),
      el("button", {
        type: "button",
        class: "btn btn-danger",
        text: "حذف",
        "data-delete-file": row.id,
        "data-path": row.storage_path || "",
      }),
    ]),
  ]);
}

function badge(text, extra) {
  return el("span", { class: `badge ${extra}`.trim(), text });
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
    toast("أُضيفت التذكرة إلى المعاينة المحلية فقط.");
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
  toast("حُفظت التذكرة.");
  await refreshTickets();
}

async function updateTicketStatus(id, status) {
  if (!guardWrite()) {
    renderTickets();
    return;
  }
  if (!TICKET_STATUS[status]) return;
  if (mode() === "setup") {
    const row = state.tickets.find((item) => String(item.id) === String(id));
    if (row) row.status = status;
    renderTickets();
    toast("تغيّرت الحالة في المعاينة المحلية فقط.");
    return;
  }
  const { error } = await state.client.from("support_tickets").update({ status }).eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast("تم تحديث حالة التذكرة.");
  await refreshTickets();
}

async function deleteTicket(id) {
  if (!guardWrite()) return;
  if (!window.confirm("حذف هذه التذكرة؟")) return;
  if (mode() === "setup") {
    state.tickets = state.tickets.filter((item) => String(item.id) !== String(id));
    renderTickets();
    toast("حُذفت التذكرة من المعاينة المحلية.");
    return;
  }
  const { error } = await state.client.from("support_tickets").delete().eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast("حُذفت التذكرة.");
  await refreshTickets();
}

async function createProject() {
  if (!guardWrite()) return;
  const payload = {
    name: $("project-name").value.trim(),
    organization: $("project-organization").value.trim(),
    status: $("project-status").value,
    progress: Number($("project-progress").value),
    notes: $("project-notes").value.trim(),
  };
  if (!payload.name || !payload.organization) return;
  if (mode() === "setup") {
    state.projects.unshift({
      ...payload,
      id: `preview-${Date.now()}`,
      created_at: new Date().toISOString(),
      preview: true,
    });
    $("project-form").reset();
    $("project-progress-out").textContent = "0";
    renderProjects();
    toast("أُضيف المشروع إلى المعاينة المحلية فقط.");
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
  $("project-progress-out").textContent = "0";
  toast("حُفظ المشروع.");
  await refreshProjects();
}

async function updateProjectStatus(id, status) {
  if (!guardWrite()) {
    renderProjects();
    return;
  }
  if (!PROJECT_STATUS[status]) return;
  if (mode() === "setup") {
    const row = state.projects.find((item) => String(item.id) === String(id));
    if (row) row.status = status;
    renderProjects();
    toast("تغيّرت الحالة في المعاينة المحلية فقط.");
    return;
  }
  const { error } = await state.client.from("humanitarian_projects").update({ status }).eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast("تم تحديث حالة المشروع.");
  await refreshProjects();
}

async function deleteProject(id) {
  if (!guardWrite()) return;
  if (!window.confirm("حذف هذا المشروع؟")) return;
  if (mode() === "setup") {
    state.projects = state.projects.filter((item) => String(item.id) !== String(id));
    renderProjects();
    toast("حُذف المشروع من المعاينة المحلية.");
    return;
  }
  const { error } = await state.client.from("humanitarian_projects").delete().eq("id", id);
  if (error) toast(humanize(error), "danger");
  else toast("حُذف المشروع.");
  await refreshProjects();
}

async function uploadFile() {
  if (!guardWrite()) return;
  const file = $("file-input").files && $("file-input").files[0];
  if (!file) return;
  if (file.size > FILE_LIMIT) {
    toast("حجم الملف يتجاوز ٥٠ م.ب.", "danger");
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
    $("file-label").textContent = "اختيار ملف";
    renderFiles();
    toast("أُضيف الملف إلى المعاينة المحلية ولن يُرفع.");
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
  $("file-label").textContent = "اختيار ملف";
  toast("تم رفع الملف.");
  await refreshFiles();
}

async function downloadFile(id, name) {
  const row = state.documents.find((item) => String(item.id) === String(id));
  if (!row || row.preview || mode() !== "signed-in") {
    toast(mode() === "signed-in" ? "الملف غير متاح." : "التنزيل متاح بعد إعداد Supabase وتسجيل الدخول.");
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
  if (!window.confirm("حذف هذا الملف؟")) return;
  if (mode() === "setup") {
    state.documents = state.documents.filter((item) => String(item.id) !== String(id));
    renderFiles();
    toast("حُذف الملف من المعاينة المحلية.");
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
  else toast("حُذف الملف.");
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
  if (/invalid login credentials/i.test(message)) return "البريد أو كلمة المرور غير صحيحة.";
  if (/email not confirmed/i.test(message)) return "يرجى تأكيد البريد الإلكتروني أولًا.";
  if (/already registered|already been registered/i.test(message)) return "هذا البريد مسجّل مسبقًا. جرّب تسجيل الدخول.";
  if (/password/i.test(message) && /at least|weak|short/i.test(message)) return "كلمة المرور قصيرة. استخدم ٦ أحرف على الأقل.";
  if (/permission denied|42501|row-level security|rls/i.test(message)) {
    return "لا توجد صلاحية. تأكد من تنفيذ supabase/schema.sql وأنك مسجّل الدخول.";
  }
  if (/bucket|not found/i.test(message)) return "تعذّر الوصول إلى حاوية الملفات hts-files.";
  if (/failed to fetch|network|load failed|unexpected token/i.test(message)) {
    return "تعذّر الاتصال بخدمة Supabase. تحقق من العنوان في config.js.";
  }
  return "تعذّرت العملية. تحقق من الإعداد ثم أعد المحاولة.";
}

function toast(message, tone) {
  const node = el("div", { class: tone === "danger" ? "toast toast-danger" : "toast", text: message });
  $("toasts").append(node);
  window.setTimeout(() => node.remove(), 4200);
}

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("ar", { dateStyle: "medium" }).format(date);
}

function formatBytes(bytes) {
  const size = Number(bytes) || 0;
  if (size < 1024) return `${size} بايت`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} ك.ب`;
  return `${(size / (1024 * 1024)).toFixed(1)} م.ب`;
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
