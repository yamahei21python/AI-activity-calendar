// BCalendar互換カレンダー Cloudflare Workers + R2 版 v2（AI-activity-calendar）
// 保存: meta/{internal}.json / edit/{editId}->internal / view/{viewId}->internal
//       events/{internal}/{eventId}.json（1イベント1オブジェクト。同時記録で消えない）
//       recurring/{internal}/{id}.json
// v1（cal/{editId}.json 全体JSON）からは初回アクセス時に自動移行する。
const EVENT_FIELDS = ["id","memberId","eventTitle","description","startDate",
  "endDate","isAllDay","eventTypeId","originalStartTime"];
const RECURRING_FIELDS = ["id","memberId","eventTitle","description","isAllDay",
  "eventTypeId","dtstart","duration","rrule","exdates"];
const DEFAULT_SETTINGS = {time:{timezone:"Asia/Tokyo",timezoneMode:"user",
  dateFormat:"YYYY-MM-DD",timeFormat:"24h",firstDayOfWeek:0,language:"ja",
  browserLocale:"ja-JP"}};
const MAX_BODY = 512 * 1024, MAX_TITLE = 500, MAX_DESC = 100000, MAX_CHANGES = 500;

function newId(len) {
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  let out = "";
  while (out.length < len) {
    const buf = new Uint8Array(len * 2);
    crypto.getRandomValues(buf);
    for (const b of buf) {
      if (b >= 248) continue; // 62*4=248未満だけ使う（剰余バイアス回避）
      out += chars[b % 62];
      if (out.length === len) break;
    }
  }
  return out;
}
const nowIso = () => new Date().toISOString();
function pick(obj, fields) {
  const out = {};
  for (const k of fields) if (obj && obj[k] !== undefined && obj[k] !== null) out[k] = obj[k];
  return out;
}
const clip = (v, n) => typeof v === "string" ? v.slice(0, n) : v;
const codePointLen = (v) => Array.from(typeof v === "string" ? v : "").length;
// ISO 8601 date-time with an explicit timezone (+09:00 or Z). Naive/date-only
// strings are rejected so stored records are unambiguous (README contract).
const ISO_TZ_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?:Z|[+-]\d{2}:\d{2})$/;
function validIsoTz(v) {
  return typeof v === "string" && ISO_TZ_RE.test(v) && !isNaN(Date.parse(v));
}
function hasValue(v) { return v !== undefined && v !== null; }
function validEvent(ev, recurring=false) {
  if (!ev || typeof ev !== "object" || Array.isArray(ev)) return "event must be an object";
  if (hasValue(ev.id) && !/^[A-Za-z0-9_-]{1,128}$/.test(String(ev.id)))
    return "id must match [A-Za-z0-9_-]{1,128}";
  for (const f of ["eventTitle","description","memberId","eventTypeId"])
    if (hasValue(ev[f]) && typeof ev[f] !== "string") return f + " must be a string";
  if (codePointLen(ev.eventTitle) > MAX_TITLE) return "eventTitle too long (max 500 chars)";
  if (codePointLen(ev.description) > MAX_DESC) return "description too long (max 100000 chars)";
  if (recurring) {
    if (!hasValue(ev.dtstart)) return "dtstart is required";
    if (!validIsoTz(ev.dtstart)) return "dtstart must be an ISO date string with timezone (+09:00 or Z)";
  } else {
    if (!hasValue(ev.startDate)) return "startDate is required";
    if (!validIsoTz(ev.startDate)) return "startDate must be an ISO date string with timezone (+09:00 or Z)";
    if (hasValue(ev.endDate)) {
      if (!validIsoTz(ev.endDate)) return "endDate must be an ISO date string with timezone (+09:00 or Z)";
      if (Date.parse(ev.endDate) < Date.parse(ev.startDate)) return "endDate before startDate";
    }
  }
  return null;
}
// Empty/missing memberId means "no member" (the Web UI sends "" when the
// member field is blank); any non-empty id must be registered in teamMembers.
function validMember(ev, meta) {
  if (!ev || typeof ev !== "object") return null;
  const m = ev.memberId;
  if (!hasValue(m) || m === "") return null;
  if (typeof m !== "string") return "memberId must be a string";
  const ids = (meta && Array.isArray(meta.teamMembers) ? meta.teamMembers : []).map((x) => x && x.id);
  return ids.includes(m) ? null : "memberId must be a registered team member";
}
function cleanEvent(ev) {
  ev = pick(ev, EVENT_FIELDS);
  ev.id = String(ev.id ?? (Date.now() + "-" + newId(6)));
  ev.eventTitle = ev.eventTitle || "";
  ev.description = ev.description ?? "";
  ev.isAllDay = !!ev.isAllDay; ev.eventTypeId ??= "default";
  return ev;
}
function cleanRecurring(ev) {
  ev = pick(ev, RECURRING_FIELDS);
  ev.id = String(ev.id ?? ("recurring-" + Date.now() + "-" + newId(6)));
  ev.eventTitle = ev.eventTitle || "";
  ev.description = ev.description ?? "";
  ev.isAllDay = !!ev.isAllDay; ev.eventTypeId ??= "default";
  ev.exdates = Array.isArray(ev.exdates) ? ev.exdates.filter((x) => typeof x === "string") : [];
  return ev;
}
const json = (status, obj) => new Response(JSON.stringify(obj),
  {status, headers: {"Content-Type": "application/json"}});
const err = (status, detail, path) => json(status,
  {detail, status, title: {400:"Bad Request",403:"Forbidden",404:"Not Found",413:"Payload Too Large"}[status] || "Error",
   instance: path});

const r2get = async (env, key) => {
  const obj = await env.CAL_R2.get(key);
  return obj ? await obj.text() : null;
};
async function listAll(env, prefix) {
  const keys = []; let cursor;
  do {
    const page = await env.CAL_R2.list({prefix, cursor, limit: 1000});
    keys.push(...page.objects.map((o) => o.key));
    cursor = page.truncated ? page.cursor : undefined;
  } while (cursor);
  return keys;
}
async function loadObjects(env, prefix) {
  const keys = await listAll(env, prefix);
  const out = [];
  for (const k of keys) {
    const raw = await r2get(env, k);
    if (raw) { try { out.push(JSON.parse(raw)); } catch {} }
  }
  return out;
}
async function saveMeta(env, meta) {
  // metaだけ書く。ポインタを書き戻さないので、古いmetaでrotateが巻き戻らない
  meta.updatedAt = nowIso();
  await env.CAL_R2.put("meta/" + meta.internal + ".json", JSON.stringify(meta));
}
async function savePointers(env, meta) {
  await env.CAL_R2.put("edit/" + meta.id, meta.internal);
  await env.CAL_R2.put("view/" + meta.viewOnlyId, meta.internal);
}
async function migrateV1(env, anyId) {
  // v1: cal/{editId}.json / view/{viewId}->editId（テキスト）
  let raw = await r2get(env, "cal/" + anyId + ".json");
  let access = "edit";
  if (!raw) {
    const editId = await r2get(env, "view/" + anyId);
    if (editId && !editId.startsWith("{")) {
      raw = await r2get(env, "cal/" + editId + ".json");
      access = "view";
    }
  }
  if (!raw) return null;
  const old = JSON.parse(raw);
  const meta = {internal: newId(20), id: old.id, viewOnlyId: old.viewOnlyId,
    name: old.name, createdAt: old.createdAt, updatedAt: old.updatedAt,
    readAt: old.readAt, settings: old.settings, teamMembers: old.teamMembers || []};
  await saveMeta(env, meta); await savePointers(env, meta);
  for (const e of old.events || [])
    await env.CAL_R2.put(`events/${meta.internal}/${cleanEvent(e).id}.json`,
                         JSON.stringify(cleanEvent(e)));
  for (const e of old.recurringEvents || [])
    await env.CAL_R2.put(`recurring/${meta.internal}/${cleanRecurring(e).id}.json`,
                         JSON.stringify(cleanRecurring(e)));
  await env.CAL_R2.delete("cal/" + old.id + ".json");
  return {meta, access};
}
async function loadCalendar(env, anyId) {
  let internal = await r2get(env, "edit/" + anyId);
  let access = "edit";
  if (!internal) { internal = await r2get(env, "view/" + anyId); access = "view"; }
  if (internal && !internal.startsWith("{")) {
    const raw = await r2get(env, "meta/" + internal + ".json");
    if (raw) return {meta: JSON.parse(raw), access};
  }
  const migrated = await migrateV1(env, anyId);
  if (migrated) return migrated;
  return {meta: null, access: null};
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/$/, "") || "/";
    if (!path.startsWith("/api/")) {
      const types = {"/app.js": "text/javascript; charset=utf-8",
                     "/style.css": "text/css; charset=utf-8"};
      const csp = {"Content-Security-Policy":
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"};
      if (path in types) return new Response(STATIC[path.slice(1)],
        {headers: {"Content-Type": types[path], ...csp}});
      return new Response(STATIC["index.html"],
        {headers: {"Content-Type": "text/html; charset=utf-8", ...csp}});
    }
    const method = request.method;
    let body = {};
    if (["POST","PUT","PATCH"].includes(method)) {
      const text = await request.text();
      if (new TextEncoder().encode(text).length > MAX_BODY) return err(413, "Body too large", path);
      try { body = text ? JSON.parse(text) : {}; }
      catch { return err(400, "Invalid JSON", path); }
      if (!body || typeof body !== "object" || Array.isArray(body))
        return err(400, "Body must be an object", path);
    }
    if (path === "/api/calendars" && method === "POST") {
      if (env.ALLOW_CREATE !== "true") return err(403, "Calendar creation is disabled", path);
      const meta = {internal: newId(20), id: newId(20), viewOnlyId: newId(21),
        name: clip(body.name || "My Calendar", 200),
        createdAt: nowIso(), updatedAt: nowIso(), readAt: nowIso(),
        settings: body.settings || DEFAULT_SETTINGS,
        teamMembers: (body.teamMembers || []).map((m) => pick(m, ["id","name"]))};
      await saveMeta(env, meta); await savePointers(env, meta);
      for (const e of body.events || []) {
        const ev = cleanEvent(e);
        await env.CAL_R2.put(`events/${meta.internal}/${ev.id}.json`, JSON.stringify(ev));
      }
      return json(201, {id: meta.id, viewOnlyId: meta.viewOnlyId, name: meta.name});
    }
    const m = path.match(/^\/api\/calendars\/([^/]+)(\/.*)?$/);
    if (!m) return err(404, "Not found", path);
    const [, anyId, rest = ""] = m;
    const {meta, access} = await loadCalendar(env, decodeURIComponent(anyId));
    if (!meta) return err(404, "Calendar not found", path);
    const needEdit = () => access === "edit" ? null
      : err(403, "This calendar id only grants view access", path);
    const evKey = (id) => `events/${meta.internal}/${String(id).replace(/[^A-Za-z0-9_-]/g, "_")}.json`;
    const recKey = (id) => `recurring/${meta.internal}/${String(id).replace(/[^A-Za-z0-9_-]/g, "_")}.json`;

    if (method === "GET" && rest === "") {
      const pub = {viewOnlyId: meta.viewOnlyId, name: meta.name,
        createdAt: meta.createdAt, updatedAt: meta.updatedAt, readAt: meta.readAt,
        teamMembers: (meta.teamMembers || []).map((x) => pick(x, ["id","name"])),
        settings: meta.settings};
      if (access === "edit") pub.id = meta.id;
      const resp = {calendar: pub, accessLevel: access};
      if (access === "edit") resp.calendarId = meta.id;
      return json(200, resp);
    }
    if (method === "GET" && (rest === "/events" || rest === "/export.csv")) {
      let events = await loadObjects(env, `events/${meta.internal}/`);
      const recurringEvents = await loadObjects(env, `recurring/${meta.internal}/`);
      if (rest === "/events") {
        const start = url.searchParams.get("start"), end = url.searchParams.get("end");
        if (start && end)
          events = events.filter((e) => (e.endDate || "") >= start && (e.startDate || "") <= end);
        return json(200, {events, recurringEvents});
      }
      const members = Object.fromEntries((meta.teamMembers || []).map((x) => [x.id, x.name || ""]));
      const esc = (v) => {
        let s = String(v ?? "");
        if (/^\s*[=+\-@\t\r]/.test(s)) s = "'" + s; // 数式インジェクション対策
        return `"${s.replaceAll('"', '""')}"`;
      };
      const rows = [["title","start","end","all_day","member","color","description","event_id"]];
      for (const e of [...events].sort((a,b) => (a.startDate||"").localeCompare(b.startDate||"")))
        rows.push([e.eventTitle, e.startDate, e.endDate, e.isAllDay,
                   members[e.memberId] || "", e.eventTypeId, e.description, e.id]);
      return new Response("\ufeff" + rows.map((r) => r.map(esc).join(",")).join("\n"),
        {headers: {"Content-Type": "text/csv; charset=utf-8",
                   "Content-Disposition": 'attachment; filename="calendar.csv"'}});
    }
    const denied = needEdit();
    if (denied) return denied;
    if (method === "POST" && rest === "/copy") {
      if (env.ALLOW_CREATE !== "true") return err(403, "Calendar creation is disabled", path);
      const clone = {internal: newId(20), id: newId(20), viewOnlyId: newId(21),
        name: clip(body.name || meta.name + " (Copy)", 200),
        createdAt: nowIso(), updatedAt: nowIso(), readAt: nowIso(),
        settings: meta.settings, teamMembers: meta.teamMembers || []};
      await saveMeta(env, clone); await savePointers(env, clone);
      for (const e of await loadObjects(env, `events/${meta.internal}/`))
        await env.CAL_R2.put(`events/${clone.internal}/${e.id}.json`, JSON.stringify(e));
      for (const e of await loadObjects(env, `recurring/${meta.internal}/`))
        await env.CAL_R2.put(`recurring/${clone.internal}/${e.id}.json`, JSON.stringify(e));
      return json(201, {id: clone.id, viewOnlyId: clone.viewOnlyId, name: clone.name});
    }
    if (method === "POST" && rest === "/revoke-view") {
      const old = meta.viewOnlyId;
      meta.viewOnlyId = newId(21);
      await env.CAL_R2.put("view/" + meta.viewOnlyId, meta.internal);
      await saveMeta(env, meta);
      await env.CAL_R2.delete("view/" + old);
      return json(200, {viewOnlyId: meta.viewOnlyId});
    }
    if (method === "POST" && rest === "/rotate-edit") {
      const old = meta.id;
      meta.id = newId(20);
      await env.CAL_R2.put("edit/" + meta.id, meta.internal);
      await saveMeta(env, meta);
      await env.CAL_R2.delete("edit/" + old);
      return json(200, {id: meta.id});
    }
    if (method === "PATCH" && rest === "") {
      if (body.name !== undefined && typeof body.name !== "string")
        return err(400, "name must be a string", path);
      if (body.name) meta.name = clip(body.name, 200);
      await saveMeta(env, meta);
      return json(200, {name: meta.name});
    }
    if (method === "PUT" && rest === "/settings") {
      const t = (body && typeof body.time === "object" && body.time) || {};
      meta.settings = {time: pick(t, ["timezone","timezoneMode","dateFormat","timeFormat",
                                      "firstDayOfWeek","language","browserLocale"])};
      await saveMeta(env, meta);
      return json(200, meta.settings);
    }
    if (method === "DELETE" && rest === "") {
      for (const prefix of [`events/${meta.internal}/`, `recurring/${meta.internal}/`])
        for (const k of await listAll(env, prefix)) await env.CAL_R2.delete(k);
      await env.CAL_R2.delete("meta/" + meta.internal + ".json");
      await env.CAL_R2.delete("edit/" + meta.id);
      await env.CAL_R2.delete("view/" + meta.viewOnlyId);
      return new Response(null, {status: 204});
    }
    if (method === "POST" && rest === "/events") {
      const bad = validEvent(body) || validMember(body, meta); if (bad) return err(400, bad, path);
      const ev = cleanEvent(body);
      await env.CAL_R2.put(evKey(ev.id), JSON.stringify(ev));
      return json(201, ev);
    }
    if (method === "POST" && rest === "/recurring-events") {
      const bad = validEvent(body, true) || validMember(body, meta); if (bad) return err(400, bad, path);
      const ev = cleanRecurring(body);
      await env.CAL_R2.put(recKey(ev.id), JSON.stringify(ev));
      return json(201, ev);
    }
    if (method === "POST" && rest === "/team-members") {
      if ((body.id !== undefined && typeof body.id !== "string") ||
          (body.name !== undefined && typeof body.name !== "string"))
        return err(400, "id/name must be strings", path);
      const member = pick(body, ["id","name"]);
      member.name = clip(member.name || "", 200);
      member.id ??= String(Date.now()) + "-" + newId(6);
      meta.teamMembers = (meta.teamMembers || []).filter((x) => x.id !== member.id);
      meta.teamMembers.push(member);
      await saveMeta(env, meta);
      return json(201, member);
    }
    if (method === "POST" && rest === "/changes") {
      const ups = body.upsertEvents || [], dels = body.deleteEventIds || [];
      const upsR = body.upsertRecurringEvents || [], delsR = body.deleteRecurringEventIds || [];
      if (![ups, dels, upsR, delsR].every(Array.isArray))
        return err(400, "changes fields must be arrays", path);
      for (const raw of ups) { const bad = validEvent(raw) || validMember(raw, meta); if (bad) return err(400, bad, path); }
      for (const raw of upsR) { const bad = validEvent(raw, true) || validMember(raw, meta); if (bad) return err(400, bad, path); }
      if (![...dels, ...delsR].every((x) => typeof x === "string"))
        return err(400, "delete ids must be strings", path);
      if (ups.length + dels.length + upsR.length + delsR.length > MAX_CHANGES)
        return err(413, "Too many changes", path);
      for (const raw of ups) {
        const ev = cleanEvent(raw);
        await env.CAL_R2.put(evKey(ev.id), JSON.stringify(ev));
      }
      for (const id of dels) await env.CAL_R2.delete(evKey(id));
      for (const raw of upsR) {
        const ev = cleanRecurring(raw);
        await env.CAL_R2.put(recKey(ev.id), JSON.stringify(ev));
      }
      for (const id of delsR) await env.CAL_R2.delete(recKey(id));
      return new Response(null, {status: 204});
    }
    const em = rest.match(/^\/events\/([^/]+)$/);
    if (em && method === "PUT") {
      const bad = validEvent({...body, id: decodeURIComponent(em[1])}) ||
        validMember({...body, id: decodeURIComponent(em[1])}, meta);
      if (bad) return err(400, bad, path);
      const ev = cleanEvent({...body, id: decodeURIComponent(em[1])});
      await env.CAL_R2.put(evKey(ev.id), JSON.stringify(ev));
      return json(200, ev);
    }
    if (em && method === "DELETE") {
      await env.CAL_R2.delete(evKey(decodeURIComponent(em[1])));
      await env.CAL_R2.delete(recKey(decodeURIComponent(em[1])));
      return new Response(null, {status: 204});
    }
    return err(404, "Not found", path);
  },
};
