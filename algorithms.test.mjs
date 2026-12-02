import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import {
  analyzeProject,
  buildOpsModel,
  computeInsights,
  encodeResourceTag,
  expandTerms,
  isFuzzyMatch,
  isSearchActive,
  levenshtein,
  normalizeText,
  parseResourceHints,
  scoreTicket,
  sortTickets,
  stripResourceTag,
} from "./algorithms.js";
import { landAt } from "./globe.js";
import { LOCALES, dictionary } from "./i18n.js";

const NOW = Date.parse("2026-12-02T12:00:00Z");

test("arabic and latin text is normalized for search", () => {
  assert.equal(normalizeText("إِدارةُ المشاريعِ على شبكة"), "اداره المشاريع علي شبكه");
  assert.equal(normalizeText("آلاء"), "الاء");
  assert.equal(normalizeText("Café VPN"), "cafe vpn");
  assert.equal(levenshtein("kitten", "sitting"), 3);
});

test("fuzzy search matches arabic variants, latin typos, and synonyms", () => {
  const blob = expandTerms("انقطاع الشبكة في المكتب", "network", "urgent", "open");
  assert.equal(isSearchActive("ا"), false);
  assert.equal(isFuzzyMatch("شبكه", blob), true);
  assert.equal(isFuzzyMatch("network", blob), true);
  assert.equal(isFuzzyMatch("عاجله", blob), true);
  assert.equal(isFuzzyMatch("urgnt", "urgent network outage"), true);
  assert.equal(isFuzzyMatch("لينكس", blob), false);
  assert.equal(isFuzzyMatch("vpn", "Field office VPN drop"), true);
  assert.equal(isFuzzyMatch("تَحْدِيث", "تعذر تحديث خادم لينكس"), true);
  assert.equal(isFuzzyMatch("odoo", "open linux ticket"), false);
});

test("ticket scores stay in range and follow severity, age, and closure", () => {
  const urgent = scoreTicket({
    priority: "urgent",
    status: "open",
    system: "network",
    created_at: "2026-12-01T12:00:00Z",
  }, NOW);
  const low = scoreTicket({
    priority: "low",
    status: "open",
    system: "other",
    created_at: "2026-12-02T11:00:00Z",
  }, NOW);
  const resolved = scoreTicket({
    priority: "urgent",
    status: "resolved",
    system: "network",
    created_at: "2026-11-01T12:00:00Z",
  }, NOW);
  for (const row of [urgent, low, resolved]) {
    assert.ok(row.score >= 0 && row.score <= 100);
  }
  assert.equal(urgent.band, "critical");
  assert.equal(urgent.breached, true);
  assert.ok(urgent.score > low.score);
  assert.ok(resolved.score < 40);
  assert.equal(resolved.breached, false);
  const ranked = sortTickets([
    { id: "low", priority: "low", status: "open", system: "other", created_at: "2026-12-02T11:00:00Z" },
    { id: "urgent", priority: "urgent", status: "open", system: "network", created_at: "2026-12-01T12:00:00Z" },
  ], "smart", NOW);
  assert.deepEqual(ranked.map((row) => row.id), ["urgent", "low"]);
});

test("project health detects stalls, timeline, and resource balance", () => {
  const stalled = analyzeProject({
    status: "active",
    progress: 15,
    notes: "الميزانية: 12000\nالمستفيدون: 4000",
    created_at: "2026-06-01T09:00:00Z",
    updated_at: "2026-07-15T09:00:00Z",
  }, NOW);
  const healthy = analyzeProject({
    status: "active",
    progress: 80,
    notes: "الميزانية: 180000\nالمستفيدون: 600",
    created_at: "2026-11-01T09:00:00Z",
    updated_at: "2026-12-01T09:00:00Z",
  }, NOW);
  assert.equal(stalled.stalled, true);
  assert.equal(stalled.riskBand, "high");
  assert.ok(stalled.recommendations.includes("stalled"));
  assert.ok(stalled.recommendations.includes("underfunded"));
  assert.ok(healthy.health > stalled.health);
  assert.ok(healthy.recommendations.includes("ahead"));
  assert.equal(parseResourceHints("الميزانية: ١٢٬٠٠٠\nالمستفيدون: ٤٠٠").budget, 12000);
  const notes = encodeResourceTag("ملاحظة ميدانية", 180000, 600);
  assert.match(notes, /\[hts:budget=180000;beneficiaries=600\]/);
  assert.equal(stripResourceTag(notes), "ملاحظة ميدانية");
  const insights = computeInsights({
    tickets: [{ priority: "low", status: "closed", system: "other", created_at: "2026-12-01T00:00:00Z" }],
    projects: [{ status: "completed", progress: 100, notes: "", created_at: "2026-11-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z" }],
    documents: [{ size_bytes: 2048 }],
  }, NOW);
  assert.ok(insights.readiness.index >= 0 && insights.readiness.index <= 100);
  assert.equal(insights.storage.fileCount, 1);
});

test("operations model uses real records and leaves empty rates blank", () => {
  const empty = buildOpsModel({ tickets: [], projects: [], documents: [] }, NOW);
  assert.equal(empty.insights.readiness.index, null);
  assert.equal(empty.openCount, 0);
  assert.equal(empty.markers.length, 0);
  assert.ok(empty.checks.every((check) => check.value == null));
  const live = buildOpsModel({
    tickets: [{
      id: "n1",
      title: "Network down",
      priority: "urgent",
      status: "open",
      system: "network",
      created_at: "2026-12-02T08:00:00Z",
    }],
    projects: [],
    documents: [],
  }, NOW);
  assert.equal(live.openCount, 1);
  assert.equal(live.markers.length, 1);
  assert.equal(typeof live.health.network.score, "number");
  assert.equal(live.health.endpoint.score, null);
  assert.equal(live.checks.find((check) => check.id === "projects").value, null);
  assert.equal(landAt(30, 31), true);
  assert.equal(landAt(51.5, -0.1), true);
  assert.equal(landAt(0, -160), false);
});

test("every locale translates the full catalog", () => {
  const packs = dictionary();
  const keys = Object.keys(packs.ar);
  assert.ok(keys.length > 180);
  for (const locale of LOCALES) {
    const pack = packs[locale.code];
    assert.ok(pack, locale.code);
    for (const key of keys) {
      assert.equal(typeof pack[key], "string", `${locale.code}:${key}`);
      assert.ok(pack[key].trim(), `${locale.code}:${key}`);
    }
    assert.match(pack["score.detail"], /\{severity\}/);
    assert.match(pack["health.expected"], /\{value\}/);
    assert.equal(pack["system.linux"], locale.code === "ar" ? "لينكس" : "Linux");
  }
  assert.equal(LOCALES.find((locale) => locale.code === "ar").dir, "rtl");
  assert.ok(LOCALES.filter((locale) => locale.code !== "ar").every((locale) => locale.dir === "ltr"));
});

test("interface keys used by the page exist in arabic and english", () => {
  const html = fs.readFileSync(new URL("./index.html", import.meta.url), "utf8");
  const app = fs.readFileSync(new URL("./app.js", import.meta.url), "utf8");
  const packs = dictionary();
  const used = new Set();
  for (const source of [html, app]) {
    for (const match of source.matchAll(/data-i18n(?:-placeholder|-aria)?="([^"]+)"/g)) used.add(match[1]);
    for (const match of source.matchAll(/\bt\(\s*"([^"]+)"/g)) used.add(match[1]);
  }
  const dynamic = [
    "status.open", "status.in_progress", "status.waiting", "status.resolved", "status.closed",
    "system.linux", "system.windows", "system.odoo", "system.network", "system.other",
    "priority.low", "priority.medium", "priority.high", "priority.urgent",
    "projectStatus.planning", "projectStatus.active", "projectStatus.paused", "projectStatus.completed",
    "score.band.critical", "score.band.high", "score.band.medium", "score.band.low",
    "risk.high", "risk.medium", "risk.low",
    "rec.on-track", "rec.ahead", "rec.behind", "rec.stalled", "rec.paused",
    "rec.incomplete-close", "rec.underfunded", "rec.costly", "rec.add-resources",
    "kpi.band.ready", "kpi.band.steady", "kpi.band.watch", "kpi.band.critical",
  ];
  for (const key of [...used, ...dynamic]) {
    assert.ok(packs.ar[key], key);
    assert.ok(packs.en[key], key);
  }
});

test("live portal files stay pointed at the existing backend", () => {
  const config = fs.readFileSync(new URL("./config.js", import.meta.url), "utf8");
  const cname = fs.readFileSync(new URL("./CNAME", import.meta.url), "utf8").trim();
  const schema = fs.readFileSync(new URL("./supabase/schema.sql", import.meta.url), "utf8");
  assert.match(config, /olwffvwkpkykkelfntst\.supabase\.co/);
  assert.match(config, /sb_publishable_/);
  assert.equal(cname, "htssd.dpdns.org");
  assert.match(schema, /support_tickets/);
  assert.match(schema, /humanitarian_projects/);
  assert.match(schema, /documents_meta/);
  assert.match(schema, /hts-files/);
});
