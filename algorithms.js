/**
 * Local operational algorithms for the HTS portal.
 * No network calls. Ticket priority, project health, fuzzy search, and readiness
 * are deterministic functions of the records already loaded in the browser.
 */

const PRIORITY_BASE = { low: 12, medium: 32, high: 48, urgent: 62 };
const STATUS_LOAD = { open: 10, in_progress: 4, waiting: 12, resolved: 0, closed: 0 };
const SYSTEM_WEIGHT = { network: 10, linux: 8, odoo: 7, windows: 5, other: 3 };
const SLA_HOURS = { urgent: 4, high: 24, medium: 72, low: 168 };
const MATCH_MIN = 0.64;
const PROJECT_CYCLE_DAYS = 120;
const SOFT_STORAGE_CAP = 2 * 1024 * 1024 * 1024;

const SYNONYMS = {
  linux: "linux لينكس",
  windows: "windows ويندوز",
  odoo: "odoo أودو اودو",
  network: "network شبكة الشبكات شبكه",
  other: "other أخرى اخري",
  open: "open مفتوحة مفتوح",
  in_progress: "in progress قيد المعالجة",
  waiting: "waiting بانتظار انتظار",
  resolved: "resolved تم الحل محلولة",
  closed: "closed مغلقة مغلق",
  low: "low منخفضة منخفض",
  medium: "medium متوسطة متوسط",
  high: "high عالية عالي",
  urgent: "urgent عاجلة عاجل",
  planning: "planning تخطيط",
  active: "active نشط",
  paused: "paused متوقف",
  completed: "completed مكتمل مكتملة",
};

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function normalizeDigits(value) {
  return String(value ?? "")
    .replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
    .replace(/[۰-۹]/g, (digit) => String(digit.charCodeAt(0) - 0x06f0))
    .replace(/[٬،]/g, ",");
}

export function parseLooseNumber(value) {
  const cleaned = normalizeDigits(value).replace(/,/g, "").replace(/[^\d.]/g, "");
  if (!cleaned) return null;
  const number = Number(cleaned);
  return Number.isFinite(number) && number > 0 ? number : null;
}

export function normalizeText(value) {
  return normalizeDigits(value)
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, "")
    .replace(/[أإآٱ]/g, "ا")
    .replace(/ة/g, "ه")
    .replace(/ى/g, "ي")
    .replace(/ؤ/g, "و")
    .replace(/ئ/g, "ي")
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function levenshtein(a, b) {
  if (a === b) return 0;
  const rows = a.length;
  const cols = b.length;
  if (!rows) return cols;
  if (!cols) return rows;
  let previous = new Array(cols + 1);
  let current = new Array(cols + 1);
  for (let col = 0; col <= cols; col += 1) previous[col] = col;
  for (let row = 1; row <= rows; row += 1) {
    current[0] = row;
    const leftCode = a.charCodeAt(row - 1);
    for (let col = 1; col <= cols; col += 1) {
      const cost = leftCode === b.charCodeAt(col - 1) ? 0 : 1;
      current[col] = Math.min(
        current[col - 1] + 1,
        previous[col] + 1,
        previous[col - 1] + cost,
      );
    }
    const swap = previous;
    previous = current;
    current = swap;
  }
  return previous[cols];
}

function stripArticle(token) {
  return token.startsWith("ال") && token.length > 3 ? token.slice(2) : token;
}

function tokenSimilarity(queryToken, textToken) {
  if (!queryToken || !textToken) return 0;
  if (queryToken === textToken) return 1;
  const query = stripArticle(queryToken);
  const text = stripArticle(textToken);
  if (!query || !text) return 0;
  if (query === text) return 0.98;
  if (query.length >= 2 && (text.includes(query) || query.includes(text))) {
    const ratio = Math.min(query.length, text.length) / Math.max(query.length, text.length);
    return ratio >= 0.5 ? 0.78 + 0.2 * ratio : 0;
  }
  if (query.length < 3 || Math.max(query.length, text.length) > 40) return 0;
  const distance = levenshtein(query, text);
  const maxLength = Math.max(query.length, text.length);
  const allowed = query.length <= 4 ? 1 : query.length <= 8 ? 2 : 3;
  if (distance <= allowed) return 1 - distance / (maxLength + 0.5);
  if (query.length >= 4 && text.length > query.length && text.length <= 32) {
    let best = 0;
    for (let index = 0; index <= text.length - query.length; index += 1) {
      const slice = text.slice(index, index + query.length);
      const sliceDistance = levenshtein(query, slice);
      if (sliceDistance <= 1) best = Math.max(best, 1 - sliceDistance / (query.length + 0.5));
    }
    return best;
  }
  return 0;
}

export function matchScore(query, text) {
  const normalizedQuery = normalizeText(query);
  const normalizedText = normalizeText(text);
  if (!normalizedQuery) return { score: 1, min: 1 };
  if (!normalizedText) return { score: 0, min: 0 };
  if (normalizedText.includes(normalizedQuery)) return { score: 1, min: 1 };
  const queryTokens = normalizedQuery.split(" ").filter(Boolean);
  const textTokens = normalizedText.split(" ").filter(Boolean);
  if (!queryTokens.length || !textTokens.length) return { score: 0, min: 0 };
  let sum = 0;
  let min = 1;
  queryTokens.forEach((queryToken) => {
    let best = normalizedText.includes(queryToken) ? 1 : 0;
    if (best < 1) {
      textTokens.forEach((textToken) => {
        best = Math.max(best, tokenSimilarity(queryToken, textToken));
      });
    }
    sum += best;
    min = Math.min(min, best);
  });
  return { score: sum / queryTokens.length, min };
}

export function isSearchActive(query) {
  return normalizeText(query).length >= 2;
}

export function rankMatches(query, rows, textOf) {
  if (!isSearchActive(query)) return rows;
  return rows
    .map((row) => ({ row, score: matchScore(query, textOf(row)) }))
    .filter((item) => item.score.min >= MATCH_MIN)
    .sort((a, b) => b.score.score - a.score.score)
    .map((item) => item.row);
}

export function isFuzzyMatch(query, text) {
  if (!isSearchActive(query)) return true;
  return matchScore(query, text).min >= MATCH_MIN;
}

export function expandTerms(...values) {
  return values
    .flatMap((value) => {
      const raw = String(value ?? "").trim();
      if (!raw) return [];
      return [raw, SYNONYMS[raw] || ""];
    })
    .filter(Boolean)
    .join(" ");
}

export function scoreTicket(ticket, now = Date.now()) {
  const priority = PRIORITY_BASE[ticket?.priority] != null ? ticket.priority : "medium";
  const status = STATUS_LOAD[ticket?.status] != null ? ticket.status : "open";
  const system = SYSTEM_WEIGHT[ticket?.system] != null ? ticket.system : "other";
  const created = Date.parse(ticket?.created_at);
  const ageHours = Number.isFinite(created) ? Math.max(0, (now - created) / 36e5) : 0;
  const severity = PRIORITY_BASE[priority];
  const statusLoad = STATUS_LOAD[status];
  const systemWeight = SYSTEM_WEIGHT[system];
  const terminal = status === "resolved" || status === "closed";
  let time = 0;
  let breached = false;
  if (!terminal) {
    const ratio = ageHours / SLA_HOURS[priority];
    breached = ageHours > SLA_HOURS[priority];
    time = Math.round(20 * (1 - Math.exp(-ratio * 0.95)));
    const days = ageHours / 24;
    if (days > 5) time += Math.min(6, Math.round(Math.log2(days - 3)));
  }
  let score = severity + statusLoad + systemWeight + time;
  if (status === "resolved") score = Math.round((severity + systemWeight) * 0.28);
  if (status === "closed") score = Math.round((severity + systemWeight) * 0.12);
  score = clamp(Math.round(score), 0, 100);
  const band = score >= 80 ? "critical" : score >= 60 ? "high" : score >= 40 ? "medium" : "low";
  return {
    score,
    band,
    breached,
    ageHours,
    parts: { severity, status: statusLoad, system: systemWeight, time },
  };
}

export function stripResourceTag(notes) {
  return String(notes ?? "")
    .replace(/\s*\[hts:[^\]]*\]\s*/gi, " ")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function encodeResourceTag(notes, budget, beneficiaries) {
  const clean = stripResourceTag(notes);
  const parts = [];
  const budgetNumber = Number(budget);
  const people = Number(beneficiaries);
  if (Number.isFinite(budgetNumber) && budgetNumber > 0) parts.push(`budget=${Math.round(budgetNumber)}`);
  if (Number.isFinite(people) && people > 0) parts.push(`beneficiaries=${Math.round(people)}`);
  if (!parts.length) return clean.slice(0, 4000);
  const tag = `[hts:${parts.join(";")}]`;
  const room = Math.max(0, 4000 - tag.length - 1);
  const body = clean.slice(0, room).trim();
  return body ? `${body}\n${tag}` : tag;
}

export function parseResourceHints(notes = "") {
  const text = normalizeDigits(notes);
  const meta = text.match(/\[hts:([^\]]+)\]/i);
  let budget = null;
  let beneficiaries = null;
  if (meta) {
    const budgetMatch = meta[1].match(/budget=(\d+(?:\.\d+)?)/i);
    const peopleMatch = meta[1].match(/beneficiaries=(\d+(?:\.\d+)?)/i);
    if (budgetMatch) budget = Number(budgetMatch[1]);
    if (peopleMatch) beneficiaries = Number(peopleMatch[1]);
  }
  if (budget == null) {
    const match = text.match(/(?:الميزانية|ميزانية|budget)\s*[:：]?\s*(\d[\d,]*)/i);
    if (match) budget = Number(match[1].replace(/,/g, ""));
  }
  if (beneficiaries == null) {
    const match = text.match(/(?:عدد\s+المستفيدين|المستفيدون|المستفيدين|مستفيدين|مستفيدون|beneficiaries|beneficiary)\s*[:：]?\s*(\d[\d,]*)/i);
    if (match) beneficiaries = Number(match[1].replace(/,/g, ""));
  }
  if (!(budget > 0)) budget = null;
  if (!(beneficiaries > 0)) beneficiaries = null;
  return { budget, beneficiaries };
}

function resourceScore(budget, beneficiaries) {
  if (!(budget > 0) || !(beneficiaries > 0)) {
    return { points: 8, flag: budget > 0 || beneficiaries > 0 ? "partial" : "unknown" };
  }
  const perPerson = budget / beneficiaries;
  if (perPerson < 15) return { points: 3, flag: "underfunded" };
  if (perPerson < 40) return { points: 8, flag: "thin" };
  if (perPerson <= 900) return { points: 15, flag: "balanced" };
  if (perPerson <= 3000) return { points: 8, flag: "costly" };
  return { points: 4, flag: "inefficient" };
}

export function analyzeProject(project, now = Date.now()) {
  const progress = clamp(Number(project?.progress) || 0, 0, 100);
  const status = ["planning", "active", "paused", "completed"].includes(project?.status)
    ? project.status
    : "planning";
  const created = Date.parse(project?.created_at);
  const updated = Date.parse(project?.updated_at || project?.created_at);
  const ageDays = Number.isFinite(created) ? Math.max(0, (now - created) / 864e5) : 0;
  const idleDays = Number.isFinite(updated) ? Math.max(0, (now - updated) / 864e5) : ageDays;

  let expected = 0;
  if (status === "completed") expected = 100;
  else if (status === "planning") expected = Math.min(25, (ageDays / 45) * 25);
  else if (status === "paused") expected = progress;
  else expected = Math.min(100, (ageDays / PROJECT_CYCLE_DAYS) * 100);

  const gap = expected - progress;
  let timeline = 40;
  if (status === "paused") timeline = 22;
  else if (gap > 0) timeline = Math.max(0, Math.round(40 - gap * 0.7));

  let coherence = 18;
  if (status === "completed") coherence = progress >= 90 ? 25 : progress >= 70 ? 16 : 8;
  else if (status === "active") coherence = progress >= 10 || ageDays < 14 ? 22 : 8;
  else if (status === "planning") coherence = ageDays < 30 || progress >= 10 ? 20 : 9;
  else coherence = 10;

  const stalled = (status === "active" || status === "planning")
    && idleDays >= 21
    && progress < 90
    && (gap >= 20 || (progress < 35 && ageDays >= 21));
  let stall = 20;
  if (stalled) stall = Math.max(0, 20 - Math.round((idleDays - 21) / 4));
  else if (status === "paused" && idleDays > 30) stall = 6;

  const hints = parseResourceHints(project?.notes || "");
  const resources = resourceScore(hints.budget, hints.beneficiaries);
  const health = clamp(Math.round(timeline + coherence + stall + resources.points), 0, 100);
  const risk = 100 - health;
  const riskBand = risk >= 60 ? "high" : risk >= 35 ? "medium" : "low";

  const recommendations = [];
  if (stalled) recommendations.push("stalled");
  if (status === "paused") recommendations.push("paused");
  if (gap > 15 && status !== "completed" && status !== "paused") recommendations.push("behind");
  if (status === "completed" && progress < 90) recommendations.push("incomplete-close");
  if (resources.flag === "underfunded" || resources.flag === "thin") recommendations.push("underfunded");
  if (resources.flag === "costly" || resources.flag === "inefficient") recommendations.push("costly");
  if (gap < -12 && (status === "active" || status === "planning")) recommendations.push("ahead");
  const severe = recommendations.some((code) => (
    code === "stalled" || code === "behind" || code === "paused" || code === "underfunded" || code === "incomplete-close"
  ));
  if (!severe && health >= 72) recommendations.unshift("on-track");
  if (!recommendations.length) recommendations.push("on-track");
  if (resources.flag === "unknown" || resources.flag === "partial") recommendations.push("add-resources");

  return {
    health,
    risk,
    riskBand,
    stalled,
    gap: Math.round(gap),
    expected: Math.round(expected),
    recommendations,
    resourceFlag: resources.flag,
    budget: hints.budget,
    beneficiaries: hints.beneficiaries,
  };
}

function countBy(rows, key, order) {
  return order.map((id) => ({
    id,
    count: rows.filter((row) => row[key] === id).length,
  }));
}

export function computeInsights(source = {}, now = Date.now()) {
  const tickets = Array.isArray(source.tickets) ? source.tickets : [];
  const projects = Array.isArray(source.projects) ? source.projects : [];
  const documents = Array.isArray(source.documents) ? source.documents : [];
  const scored = tickets.map((ticket) => scoreTicket(ticket, now));
  const open = scored.filter((_, index) => {
    const status = tickets[index].status;
    return status !== "resolved" && status !== "closed";
  });
  let ticketScore = 80;
  if (tickets.length && !open.length) ticketScore = 94;
  else if (open.length) {
    const average = open.reduce((sum, row) => sum + row.score, 0) / open.length;
    const breaches = open.filter((row) => row.breached).length;
    ticketScore = clamp(Math.round(100 - average * 0.7 - breaches * 3), 0, 100);
  }

  const projectScore = projects.length
    ? projects.reduce((sum, project) => sum + analyzeProject(project, now).health, 0) / projects.length
    : 78;
  const totalBytes = documents.reduce((sum, file) => sum + (Number(file.size_bytes) || 0), 0);
  const ratio = totalBytes / SOFT_STORAGE_CAP;
  const storageScore = clamp(Math.round(100 - Math.min(1, ratio) * 100), 0, 100);
  const parts = [];
  if (tickets.length) parts.push({ weight: 0.46, score: ticketScore });
  if (projects.length) parts.push({ weight: 0.4, score: projectScore });
  if (documents.length) parts.push({ weight: 0.14, score: storageScore });
  const weightSum = parts.reduce((sum, part) => sum + part.weight, 0);
  const index = weightSum
    ? clamp(Math.round(parts.reduce((sum, part) => sum + part.weight * part.score, 0) / weightSum), 0, 100)
    : null;
  const band = index == null ? null : index >= 85 ? "ready" : index >= 70 ? "steady" : index >= 50 ? "watch" : "critical";
  const averageProgress = projects.length
    ? projects.reduce((sum, project) => sum + clamp(Number(project.progress) || 0, 0, 100), 0) / projects.length
    : 0;

  return {
    readiness: {
      index,
      band,
      ticketScore: Math.round(ticketScore),
      projectScore: Math.round(projectScore),
      storageScore,
      openCount: open.length,
      breachCount: open.filter((row) => row.breached).length,
      provisional: index == null,
    },
    byStatus: countBy(tickets, "status", ["open", "in_progress", "waiting", "resolved", "closed"]),
    byPriority: countBy(tickets, "priority", ["urgent", "high", "medium", "low"]),
    averageProgress,
    storage: {
      totalBytes,
      fileCount: documents.length,
      softCap: SOFT_STORAGE_CAP,
      ratio,
    },
  };
}

const OPEN_STATUS = new Set(["open", "in_progress", "waiting"]);

function weekSeries(scored, now) {
  const week = 7 * 864e5;
  const series = [];
  for (let index = 7; index >= 0; index -= 1) {
    const start = now - (index + 1) * week;
    const end = now - index * week;
    const rows = scored.filter((row) => {
      const created = Date.parse(row.ticket.created_at);
      return created >= start && created < end;
    });
    series.push({
      count: rows.length,
      avgScore: rows.length ? rows.reduce((sum, row) => sum + row.score, 0) / rows.length : 0,
    });
  }
  return series;
}

function domainHealth(openRows, systems) {
  const rows = openRows.filter((row) => systems.includes(row.ticket.system));
  if (!rows.length) return { score: null, open: 0 };
  const average = rows.reduce((sum, row) => sum + row.score, 0) / rows.length;
  return { score: clamp(Math.round(100 - average), 0, 100), open: rows.length };
}

export function buildOpsModel(source = {}, now = Date.now()) {
  const insights = computeInsights(source, now);
  const tickets = Array.isArray(source.tickets) ? source.tickets : [];
  const projects = Array.isArray(source.projects) ? source.projects : [];
  const documents = Array.isArray(source.documents) ? source.documents : [];
  const scored = tickets.map((ticket) => ({ ticket, ...scoreTicket(ticket, now) }));
  const open = scored.filter((row) => OPEN_STATUS.has(row.ticket.status));
  const bands = ["critical", "high", "medium", "low"].map((id) => ({
    id,
    count: open.filter((row) => row.band === id).length,
  }));
  const withResources = projects.filter((project) => {
    const hints = parseResourceHints(project.notes || "");
    return hints.budget > 0 && hints.beneficiaries > 0;
  });
  const checks = [
    {
      id: "sla",
      value: open.length ? Math.round((100 * open.filter((row) => !row.breached).length) / open.length) : null,
    },
    {
      id: "projects",
      value: projects.length
        ? Math.round((100 * projects.filter((project) => analyzeProject(project, now).health >= 70).length) / projects.length)
        : null,
    },
    {
      id: "closure",
      value: tickets.length
        ? Math.round((100 * tickets.filter((ticket) => ticket.status === "resolved" || ticket.status === "closed").length) / tickets.length)
        : null,
    },
    {
      id: "storage",
      value: documents.length ? insights.readiness.storageScore : null,
    },
    {
      id: "coverage",
      value: projects.length ? Math.round((100 * withResources.length) / projects.length) : null,
    },
  ];
  return {
    insights,
    bands,
    series: weekSeries(scored, now),
    health: {
      network: domainHealth(open, ["network"]),
      endpoint: domainHealth(open, ["linux", "windows"]),
      apps: domainHealth(open, ["odoo", "other"]),
      data: documents.length
        ? { score: insights.readiness.storageScore, open: documents.length }
        : { score: null, open: 0 },
    },
    checks,
    events: scored
      .slice()
      .sort((a, b) => Date.parse(b.ticket.created_at || 0) - Date.parse(a.ticket.created_at || 0))
      .slice(0, 6),
    bySystem: ["linux", "windows", "odoo", "network", "other"].map((id) => ({
      id,
      count: tickets.filter((ticket) => ticket.system === id).length,
    })),
    markers: open.map((row) => ({ id: row.ticket.id, band: row.band })),
    openCount: open.length,
  };
}

export function sortTickets(tickets, mode, now = Date.now()) {
  const copy = tickets.slice();
  if (mode === "smart") {
    copy.sort((a, b) => {
      const delta = scoreTicket(b, now).score - scoreTicket(a, now).score;
      if (delta) return delta;
      return Date.parse(b.created_at || 0) - Date.parse(a.created_at || 0);
    });
    return copy;
  }
  copy.sort((a, b) => Date.parse(b.created_at || 0) - Date.parse(a.created_at || 0));
  return copy;
}
