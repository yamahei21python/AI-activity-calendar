const STATIC = {"index.html": "<!DOCTYPE html>\n<html lang=\"ja\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>共有カレンダー</title>\n<link rel=\"stylesheet\" href=\"/style.css\">\n</head>\n<body>\n<header>\n  <h1 id=\"calTitle\">共有カレンダー</h1>\n  <span id=\"viewBadge\" class=\"badge\" hidden>閲覧専用</span>\n  <div class=\"spacer\"></div>\n  <button id=\"shareBtn\">共有リンク</button>\n  <button id=\"csvBtn\">CSV</button>\n  <button id=\"addBtn\" class=\"primary\">＋ 予定</button>\n</header>\n\n<main id=\"landing\" hidden>\n  <p>アカウント不要、リンクを配るだけの共有カレンダーです。</p>\n  <button id=\"createBtn\" class=\"primary big\">新しいカレンダーを作る</button>\n</main>\n\n<main id=\"calendarMain\" hidden>\n  <div class=\"nav\">\n    <button id=\"prevBtn\">◀</button>\n    <h2 id=\"monthLabel\"></h2>\n    <button id=\"nextBtn\">▶</button>\n    <button id=\"todayBtn\">今日</button>\n  </div>\n  <div class=\"weekdays\"><span>日</span><span>月</span><span>火</span><span>水</span><span>木</span><span>金</span><span>土</span></div>\n  <div id=\"grid\"></div>\n</main>\n\n<dialog id=\"eventDialog\">\n  <form method=\"dialog\" id=\"eventForm\">\n    <h3 id=\"eventDialogTitle\">予定</h3>\n    <label>タイトル <input name=\"title\" required></label>\n    <label>メンバー名 <input name=\"member\" placeholder=\"例: たろう\"></label>\n    <label>日付 <input name=\"date\" type=\"date\" required></label>\n    <label class=\"inline\"><input name=\"allDay\" type=\"checkbox\"> 終日</label>\n    <div id=\"timeRow\">\n      <label>開始 <input name=\"startTime\" type=\"time\" value=\"09:00\"></label>\n      <label>終了 <input name=\"endTime\" type=\"time\" value=\"10:00\"></label>\n    </div>\n    <label>色\n      <select name=\"color\">\n        <option value=\"default\">緑</option><option value=\"tomato\">赤</option>\n        <option value=\"tangerine\">橙</option><option value=\"banana\">黄</option>\n        <option value=\"sage\">青緑</option><option value=\"peacock\">水色</option>\n        <option value=\"blueberry\">青</option><option value=\"lavender\">桃</option>\n        <option value=\"grape\">紫</option><option value=\"graphite\">灰</option>\n      </select>\n    </label>\n    <label>繰り返し\n      <select name=\"repeat\">\n        <option value=\"\">なし</option><option value=\"daily\">毎日</option>\n        <option value=\"weekly\">毎週</option><option value=\"monthly\">毎月</option>\n        <option value=\"yearly\">毎年</option>\n      </select>\n    </label>\n    <label id=\"repeatCountRow\" hidden>回数（空欄=無期限） <input name=\"repeatCount\" type=\"number\" min=\"1\"></label>\n    <label>説明 <textarea name=\"description\" rows=\"3\"></textarea></label>\n    <div class=\"buttons\">\n      <button type=\"button\" id=\"deleteBtn\" class=\"danger\" hidden>削除</button>\n      <div class=\"spacer\"></div>\n      <button type=\"button\" id=\"cancelBtn\">キャンセル</button>\n      <button type=\"submit\" class=\"primary\" id=\"saveBtn\">保存</button>\n    </div>\n  </form>\n</dialog>\n\n<dialog id=\"shareDialog\">\n  <h3>共有リンク</h3>\n  <div id=\"shareEditRow\">\n    <p>編集用（持っている人は誰でも編集できます）</p>\n    <input id=\"shareEdit\" readonly>\n  </div>\n  <p>閲覧専用（見るだけの人に配る）</p>\n  <input id=\"shareView\" readonly>\n  <div class=\"buttons\">\n    <button id=\"revokeBtn\" class=\"danger\">閲覧リンクを再発行</button>\n    <div class=\"spacer\"></div>\n    <button id=\"shareCloseBtn\">閉じる</button>\n  </div>\n</dialog>\n\n<script src=\"/app.js\"></script>\n</body>\n</html>\n", "style.css": "* { box-sizing: border-box; }\nbody { font-family: system-ui, sans-serif; margin: 0; color: #222; background: #fafafa; }\nheader { display: flex; align-items: center; gap: .5rem; padding: .6rem 1rem; background: #fff; border-bottom: 1px solid #ddd; flex-wrap: wrap; }\nheader h1 { font-size: 1.1rem; margin: 0; }\n.spacer { flex: 1; }\nbutton { padding: .4rem .8rem; border: 1px solid #bbb; border-radius: 6px; background: #fff; cursor: pointer; }\nbutton.primary { background: #00c853; color: #fff; border-color: #00c853; }\nbutton.danger { color: #c62828; border-color: #c62828; }\nbutton.big { font-size: 1.1rem; padding: .8rem 1.6rem; }\n.badge { background: #eee; border-radius: 4px; padding: .15rem .5rem; font-size: .8rem; }\nmain { padding: 1rem; max-width: 1100px; margin: 0 auto; }\n#landing { text-align: center; padding-top: 4rem; }\n.nav { display: flex; align-items: center; gap: .5rem; }\n.nav h2 { margin: .3rem .5rem; font-size: 1.2rem; }\n.weekdays, #grid { display: grid; grid-template-columns: repeat(7, 1fr); }\n.weekdays span { text-align: center; padding: .3rem; color: #666; font-size: .85rem; }\n.day { min-height: 96px; border: 1px solid #e0e0e0; background: #fff; padding: .25rem; overflow: hidden; }\n.day.other { background: #f3f3f3; color: #aaa; }\n.day.today .dnum { background: #00c853; color: #fff; border-radius: 50%; }\n.dnum { display: inline-block; width: 1.5rem; height: 1.5rem; line-height: 1.5rem; text-align: center; font-size: .85rem; }\n.ev { display: block; font-size: .78rem; border-radius: 4px; padding: .1rem .3rem; margin-top: .15rem; color: #222; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\ndialog { border: 1px solid #ccc; border-radius: 10px; width: min(92vw, 420px); }\ndialog label { display: block; margin: .6rem 0; font-size: .9rem; }\ndialog input, dialog select, dialog textarea { width: 100%; padding: .45rem; margin-top: .2rem; border: 1px solid #bbb; border-radius: 6px; }\ndialog label.inline input { width: auto; }\n#timeRow { display: flex; gap: .5rem; } #timeRow label { flex: 1; }\n.buttons { display: flex; gap: .5rem; margin-top: 1rem; align-items: center; }\n@media (max-width: 640px) { .day { min-height: 64px; } .ev { font-size: .68rem; } }\n", "app.js": "\"use strict\";\nconst COLORS = {default:\"#00C853\",tomato:\"#EF5350\",tangerine:\"#FF9800\",banana:\"#FDD835\",\n  sage:\"#26A69A\",peacock:\"#81D4FA\",blueberry:\"#42A5F5\",lavender:\"#F48FB1\",\n  grape:\"#AB47BC\",graphite:\"#B0BEC5\"};\nconst calId = location.pathname.slice(1);\nlet access = \"view\", calendar = null, events = [], recurring = [];\nlet viewYear, viewMonth, editing = null;\n\nconst $ = (id) => document.getElementById(id);\nconst pad = (n) => String(n).padStart(2, \"0\");\nconst dateKey = (d) => `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;\n\nasync function api(method, path, body) {\n  const res = await fetch(path, {method, headers: {\"Content-Type\": \"application/json\"},\n    body: body ? JSON.stringify(body) : undefined});\n  if (!res.ok) throw new Error(`${method} ${path}: ${res.status}`);\n  return res.status === 204 ? null : res.json();\n}\n\nasync function load() {\n  if (!calId) {\n    $(\"landing\").hidden = false;\n    $(\"addBtn\").hidden = $(\"shareBtn\").hidden = $(\"csvBtn\").hidden = true;\n    return;\n  }\n  const resp = await api(\"GET\", `/api/calendars/${calId}`);\n  calendar = resp.calendar; access = resp.accessLevel;\n  $(\"calTitle\").textContent = calendar.name;\n  document.title = calendar.name;\n  $(\"viewBadge\").hidden = access !== \"view\";\n  $(\"addBtn\").hidden = access !== \"edit\";\n  const data = await api(\"GET\", `/api/calendars/${calId}/events`);\n  events = data.events; recurring = data.recurringEvents;\n  $(\"calendarMain\").hidden = false;\n  const now = new Date();\n  if (viewYear === undefined) { viewYear = now.getFullYear(); viewMonth = now.getMonth(); }\n  render();\n}\n\nfunction memberName(id) {\n  const m = (calendar.teamMembers || []).find((m) => m.id === id);\n  return m ? m.name : \"\";\n}\n\nfunction expandRecurring(ev, from, to) {\n  const out = [];\n  const r = ev.rrule || {};\n  const interval = Math.max(1, r.interval || 1);\n  let cur = new Date(ev.dtstart);\n  const ex = new Set((ev.exdates || []).map((x) => dateKey(new Date(x))));\n  const maxCount = r.endType === \"for\" ? (r.occurrences || 0) : 1000;\n  const until = r.endType === \"until\" && (r.endDate || r.until)\n    ? new Date(r.endDate || r.until) : null;\n  let count = 0, guard = 0;\n  while (count < maxCount && guard++ < 5000) {\n    if (until && cur > until) break;\n    if (cur > to && r.frequency !== \"weekly\") break;\n    if (!ex.has(dateKey(cur)) && cur >= from && cur <= to) {\n      out.push({...ev, startDate: cur.toISOString(),\n        endDate: new Date(cur.getTime() + (ev.duration || 0)).toISOString(),\n        _recurring: true});\n    }\n    if (cur >= from || true) count++;\n    const next = new Date(cur);\n    if (r.frequency === \"daily\") next.setDate(next.getDate() + interval);\n    else if (r.frequency === \"weekly\") next.setDate(next.getDate() + 7 * interval);\n    else if (r.frequency === \"monthly\") next.setMonth(next.getMonth() + interval);\n    else if (r.frequency === \"yearly\") next.setFullYear(next.getFullYear() + interval);\n    else break;\n    cur = next;\n    if (cur > to && count > 0 && r.endType !== \"for\") {\n      if (cur > new Date(to.getTime() + 86400000 * 370)) break;\n    }\n  }\n  return out;\n}\n\nfunction render() {\n  $(\"monthLabel\").textContent = `${viewYear}年${viewMonth + 1}月`;\n  const first = new Date(viewYear, viewMonth, 1);\n  const start = new Date(first); start.setDate(1 - first.getDay());\n  const grid = $(\"grid\"); grid.innerHTML = \"\";\n  const rangeEnd = new Date(start); rangeEnd.setDate(start.getDate() + 42);\n  let all = [...events];\n  for (const ev of recurring) all = all.concat(expandRecurring(ev, start, rangeEnd));\n  const byDay = {};\n  for (const ev of all) {\n    const s = new Date(ev.startDate), e = new Date(ev.endDate);\n    for (let d = new Date(s.getFullYear(), s.getMonth(), s.getDate());\n         d <= e && d < rangeEnd; d.setDate(d.getDate() + 1)) {\n      (byDay[dateKey(d)] ||= []).push(ev);\n      if (!ev.isAllDay) break;\n    }\n  }\n  const todayKey = dateKey(new Date());\n  for (let i = 0; i < 42; i++) {\n    const d = new Date(start); d.setDate(start.getDate() + i);\n    const cell = document.createElement(\"div\");\n    cell.className = \"day\" + (d.getMonth() !== viewMonth ? \" other\" : \"\")\n      + (dateKey(d) === todayKey ? \" today\" : \"\");\n    cell.innerHTML = `<span class=\"dnum\">${d.getDate()}</span>`;\n    for (const ev of (byDay[dateKey(d)] || []).slice(0, 4)) {\n      const el = document.createElement(\"span\");\n      el.className = \"ev\";\n      el.style.background = (COLORS[ev.eventTypeId] || COLORS.default) + \"55\";\n      const time = ev.isAllDay ? \"\" :\n        `${pad(new Date(ev.startDate).getHours())}:${pad(new Date(ev.startDate).getMinutes())} `;\n      const member = memberName(ev.memberId);\n      el.textContent = time + (member ? `(${member}) ` : \"\") + ev.eventTitle;\n      el.title = ev.description || \"\";\n      el.onclick = (e) => { e.stopPropagation(); openEvent(ev); };\n      cell.appendChild(el);\n    }\n    cell.onclick = () => { if (access === \"edit\") openEvent(null, d); };\n    grid.appendChild(cell);\n  }\n}\n\nfunction openEvent(ev, day) {\n  editing = ev;\n  const f = $(\"eventForm\");\n  f.reset();\n  $(\"eventDialogTitle\").textContent = ev ? \"予定\" : \"予定を追加\";\n  $(\"deleteBtn\").hidden = !ev || access !== \"edit\";\n  $(\"saveBtn\").hidden = access !== \"edit\";\n  if (ev) {\n    const s = new Date(ev.startDate), e = new Date(ev.endDate);\n    f.title.value = ev.eventTitle || \"\";\n    f.member.value = memberName(ev.memberId);\n    f.date.value = dateKey(s);\n    f.allDay.checked = !!ev.isAllDay;\n    f.startTime.value = `${pad(s.getHours())}:${pad(s.getMinutes())}`;\n    f.endTime.value = `${pad(e.getHours())}:${pad(e.getMinutes())}`;\n    f.color.value = ev.eventTypeId || \"default\";\n    f.description.value = ev.description || \"\";\n    f.repeat.value = ev._recurring ? (ev.rrule?.frequency || \"\") : \"\";\n    f.repeatCount.value = ev.rrule?.occurrences || \"\";\n  } else {\n    f.date.value = dateKey(day || new Date());\n    f.allDay.checked = true;\n  }\n  syncForm();\n  $(\"eventDialog\").showModal();\n}\n\nfunction syncForm() {\n  const f = $(\"eventForm\");\n  $(\"timeRow\").style.display = f.allDay.checked ? \"none\" : \"flex\";\n  $(\"repeatCountRow\").hidden = !f.repeat.value;\n}\n$(\"eventForm\").allDay.onchange = syncForm;\n$(\"eventForm\").repeat.onchange = syncForm;\n$(\"cancelBtn\").onclick = () => $(\"eventDialog\").close();\n\nasync function ensureMember(name) {\n  if (!name) return \"\";\n  const found = (calendar.teamMembers || []).find((m) => m.name === name);\n  if (found) return found.id;\n  const member = await api(\"POST\", `/api/calendars/${calId}/team-members`,\n    {id: String(Date.now()), name, email: \"\"});\n  calendar.teamMembers.push(member);\n  return member.id;\n}\n\n$(\"eventForm\").onsubmit = async (e) => {\n  e.preventDefault();\n  const f = e.target;\n  const memberId = await ensureMember(f.member.value.trim());\n  const [y, mo, da] = f.date.value.split(\"-\").map(Number);\n  let start, end;\n  if (f.allDay.checked) {\n    start = new Date(y, mo - 1, da, 0, 0, 0);\n    end = new Date(y, mo - 1, da, 23, 59, 59, 999);\n  } else {\n    const [sh, sm] = f.startTime.value.split(\":\").map(Number);\n    const [eh, em] = f.endTime.value.split(\":\").map(Number);\n    start = new Date(y, mo - 1, da, sh, sm);\n    end = new Date(y, mo - 1, da, eh, em);\n  }\n  const common = {memberId, eventTitle: f.title.value,\n    description: f.description.value, isAllDay: f.allDay.checked,\n    eventTypeId: f.color.value};\n  if (f.repeat.value) {\n    const rrule = {frequency: f.repeat.value, interval: 1,\n      endType: f.repeatCount.value ? \"for\" : \"forever\"};\n    if (f.repeatCount.value) rrule.occurrences = Number(f.repeatCount.value);\n    if (f.repeat.value === \"weekly\")\n      rrule.daysOfWeek = [[\"SU\",\"MO\",\"TU\",\"WE\",\"TH\",\"FR\",\"SA\"][start.getDay()]];\n    const id = editing?._recurring ? editing.id : \"recurring-\" + Date.now();\n    await api(\"POST\", `/api/calendars/${calId}/changes`,\n      {upsertRecurringEvents: [{...common, id, dtstart: start.toISOString(),\n        duration: end - start, rrule, exdates: editing?.exdates || []}]});\n  } else {\n    const id = editing && !editing._recurring ? editing.id : String(Date.now());\n    await api(\"POST\", `/api/calendars/${calId}/events`,\n      {...common, id, startDate: start.toISOString(), endDate: end.toISOString()});\n    if (editing?._recurring)\n      await api(\"POST\", `/api/calendars/${calId}/changes`,\n        {deleteRecurringEventIds: [editing.id]});\n  }\n  $(\"eventDialog\").close();\n  load();\n};\n\n$(\"deleteBtn\").onclick = async () => {\n  if (!editing || !confirm(\"この予定を削除しますか？\")) return;\n  await api(\"DELETE\", `/api/calendars/${calId}/events/${editing.id}`);\n  $(\"eventDialog\").close();\n  load();\n};\n\n$(\"addBtn\").onclick = () => openEvent(null, new Date());\n$(\"prevBtn\").onclick = () => { viewMonth--; if (viewMonth < 0) { viewMonth = 11; viewYear--; } render(); };\n$(\"nextBtn\").onclick = () => { viewMonth++; if (viewMonth > 11) { viewMonth = 0; viewYear++; } render(); };\n$(\"todayBtn\").onclick = () => { const n = new Date(); viewYear = n.getFullYear(); viewMonth = n.getMonth(); render(); };\n$(\"csvBtn\").onclick = () => { location.href = `/api/calendars/${calId}/export.csv`; };\n$(\"createBtn\").onclick = async () => {\n  const name = prompt(\"カレンダー名\", \"みんなのカレンダー\");\n  if (name === null) return;\n  const resp = await api(\"POST\", \"/api/calendars\", {name});\n  location.href = \"/\" + resp.id;\n};\n$(\"shareBtn\").onclick = () => {\n  $(\"shareEditRow\").hidden = access !== \"edit\";\n  $(\"revokeBtn\").hidden = access !== \"edit\";\n  if (access === \"edit\") $(\"shareEdit\").value = location.origin + \"/\" + calId;\n  $(\"shareView\").value = location.origin + \"/\" + calendar.viewOnlyId;\n  $(\"shareDialog\").showModal();\n};\n$(\"shareCloseBtn\").onclick = () => $(\"shareDialog\").close();\n$(\"revokeBtn\").onclick = async () => {\n  if (!confirm(\"閲覧リンクを再発行しますか？古い閲覧リンクは使えなくなります。\")) return;\n  const resp = await api(\"POST\", `/api/calendars/${calId}/revoke-view`, {});\n  calendar.viewOnlyId = resp.viewOnlyId;\n  $(\"shareView\").value = location.origin + \"/\" + resp.viewOnlyId;\n};\n\nload().catch((e) => { document.body.innerHTML = `<main><p>読み込めませんでした: ${e.message}</p></main>`; });\n"};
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
