// Worker単体テスト（R2モック）。実行: node tests/test_worker.mjs
import worker from "../cloudflare/worker.js";
const store = new Map();
const env = { ALLOW_CREATE: "true", CAL_R2: {
  async get(k){ return store.has(k) ? {text: async()=>store.get(k)} : null; },
  async put(k,v){ store.set(k,v); },
  async delete(k){ store.delete(k); },
  async list({prefix}){ return {objects:[...store.keys()].filter(k=>k.startsWith(prefix)).map(k=>({key:k})), truncated:false}; },
}};
const call = async (method,path,body) => {
  const r = await worker.fetch(new Request("https://x"+path,{method,
    headers:{"Content-Type":"application/json"},
    body: body===undefined?undefined:(typeof body==="string"?body:JSON.stringify(body))}), env);
  const t = await r.text(); let parsed=null; try{parsed=JSON.parse(t);}catch{}
  return {status:r.status, body:parsed};
};
const eq = (got, want, label) => {
  if (got !== want) throw new Error(`${label}: got ${got}, want ${want}`);
  console.log("ok", label);
};
// v1 migration
store.set("cal/OLDedit1234567890ab.json", JSON.stringify({id:"OLDedit1234567890ab",
  viewOnlyId:"OLDview1234567890abc", name:"旧", settings:{}, teamMembers:[{id:"m1",name:"MacMuse",email:"a@b"}],
  events:[{id:"e1",eventTitle:"旧記録",startDate:"2026-12-20T00:00:00Z",endDate:"2026-12-20T01:00:00Z"}],
  recurringEvents:[]}));
store.set("view/OLDview1234567890abc","OLDedit1234567890ab");
let r = await call("GET","/api/calendars/OLDview1234567890abc/events");
eq(r.body.events.length, 1, "migrate view events");
r = await call("GET","/api/calendars/OLDview1234567890abc");
eq(JSON.stringify(r.body).includes("a@b"), false, "email stripped");
// concurrent posts
await Promise.all([1,2,3,4,5].map(i=>call("POST","/api/calendars/OLDedit1234567890ab/events",
  {id:"c"+i,eventTitle:"同時"+i,startDate:"2026-12-20T02:00:00Z",endDate:"2026-12-20T03:00:00Z"})));
r = await call("GET","/api/calendars/OLDedit1234567890ab/events");
eq(r.body.events.length, 6, "concurrent posts survive");
// validation
r = await call("POST","/api/calendars/OLDedit1234567890ab/events",{description:{x:1}});
eq(r.status, 400, "object description rejected");
r = await call("POST","/api/calendars/OLDedit1234567890ab/events","not json");
eq(r.status, 400, "invalid JSON rejected");
r = await call("POST","/api/calendars/OLDedit1234567890ab/changes",{upsertEvents:"abc"});
eq(r.status, 400, "string upsertEvents rejected");
r = await call("POST","/api/calendars/OLDedit1234567890ab/events",
  {eventTitle:"x".repeat(501)});
eq(r.status, 400, "long title rejected, not clipped");
// view cannot write / copy gated
r = await call("POST","/api/calendars/OLDview1234567890abc/events",{eventTitle:"x"});
eq(r.status, 403, "view write denied");
env.ALLOW_CREATE = "false";
r = await call("POST","/api/calendars/OLDedit1234567890ab/copy",{});
eq(r.status, 403, "copy gated when creation disabled");
env.ALLOW_CREATE = "true";
// rotate
r = await call("POST","/api/calendars/OLDedit1234567890ab/rotate-edit",{});
const newId = r.body.id;
r = await call("GET","/api/calendars/OLDedit1234567890ab/events");
eq(r.status, 404, "old edit invalid after rotate");
r = await call("GET",`/api/calendars/${newId}/events`);
eq(r.body.events.length, 6, "new edit works");
// ---- Phase E record API validation matrix ----
const api = (path, body, method="POST") => call(method, path, body);
const evUrl = `/api/calendars/${newId}/events`;
const changesUrl = `/api/calendars/${newId}/changes`;
const validEv = {id:"ok1", memberId:"m1", eventTitle:"ok", description:"d",
  startDate:"2026-12-27T10:00:00+09:00", endDate:"2026-12-27T10:30:00+09:00",
  isAllDay:false, eventTypeId:"blueberry"};
const expectStatus = async (label, path, body, status, detailIncludes) => {
  const res = await api(path, body);
  if (res.status !== status) throw new Error(`${label}: got ${res.status}, want ${status}: ${JSON.stringify(res.body)}`);
  if (detailIncludes && !String(res.body && res.body.detail || "").includes(detailIncludes))
    throw new Error(`${label}: detail=${JSON.stringify(res.body)} want ${detailIncludes}`);
  console.log("ok", label);
};
await expectStatus("valid +09:00 registered member accepted", evUrl, validEv, 201);
await expectStatus("memberId mismatch rejected 400", evUrl, {...validEv, id:"badm", memberId:"MacMuse"}, 400, "registered team member");
await expectStatus("memberId unknown rejected 400", evUrl, {...validEv, id:"badm2", memberId:"m-nope"}, 400, "registered team member");
await expectStatus("memberId number rejected 400", evUrl, {...validEv, id:"badm3", memberId:123}, 400, "must be a string");
await expectStatus("memberId blank accepted (unassigned)", evUrl, {...validEv, id:"blankm", memberId:""}, 201);
await expectStatus("memberId null treated as absent", evUrl, {...validEv, id:"nullm", memberId:null}, 201);
await expectStatus("startDate required", evUrl, {...validEv, id:"nodate", startDate:undefined}, 400, "startDate is required");
await expectStatus("startDate null rejected", evUrl, {...validEv, id:"nulldate", startDate:null}, 400, "startDate is required");
await expectStatus("startDate naive (no tz) rejected", evUrl, {...validEv, id:"naive", startDate:"2026-12-27T10:00:00"}, 400, "timezone");
await expectStatus("startDate date-only rejected", evUrl, {...validEv, id:"dateonly", startDate:"2026-12-27"}, 400, "timezone");
await expectStatus("startDate invalid rejected", evUrl, {...validEv, id:"invdate", startDate:"2026-13-40T99:99:99+09:00"}, 400, "timezone");
await expectStatus("endDate null treated as absent", evUrl, {...validEv, id:"endnull", endDate:null}, 201);
await expectStatus("endDate invalid rejected", evUrl, {...validEv, id:"badend", endDate:"nope"}, 400, "endDate");
await expectStatus("endDate before startDate rejected", evUrl, {...validEv, id:"before", endDate:"2026-12-27T09:00:00+09:00"}, 400, "before startDate");
await expectStatus("title 500 Japanese chars accepted", evUrl, {...validEv, id:"t500", eventTitle:"あ".repeat(500)}, 201);
await expectStatus("title 501 Japanese chars rejected", evUrl, {...validEv, id:"t501", eventTitle:"あ".repeat(501)}, 400, "eventTitle too long");
await expectStatus("title 500 emoji counted as 500 chars accepted", evUrl, {...validEv, id:"temoji", eventTitle:"😀".repeat(500)}, 201);
await expectStatus("description 100000 chars accepted", evUrl, {...validEv, id:"d100k", description:"あ".repeat(100000)}, 201);
await expectStatus("description 100001 chars rejected", evUrl, {...validEv, id:"d100k1", description:"あ".repeat(100001)}, 400, "description too long");
await expectStatus("id colon rejected", evUrl, {...validEv, id:"evt:1"}, 400, "id must match");
await expectStatus("changes unknown member rejected", changesUrl, {upsertEvents:[{...validEv, id:"cu", memberId:"nope"}]}, 400, "registered team member");
await expectStatus("changes valid member accepted", changesUrl, {upsertEvents:[{...validEv, id:"cv"}]}, 204);
await expectStatus("changes startDate null rejected", changesUrl, {upsertEvents:[{...validEv, id:"cn", startDate:null}]}, 400, "startDate is required");
// Broken existing events (missing dates/member, like the 3 legacy rows) must
// not block a new valid record or valid /changes.
const internal2 = store.get("edit/" + newId);
await env.CAL_R2.put(`events/${internal2}/legacy-broken.json`,
  JSON.stringify({id:"legacy-broken", eventTitle:"legacy broken", description:"", isAllDay:false, eventTypeId:"default"}));
await expectStatus("new event accepted despite broken existing event", evUrl, {...validEv, id:"afterbroken"}, 201);
await expectStatus("changes accepted despite broken existing event", changesUrl, {upsertEvents:[{...validEv, id:"afterbroken2"}]}, 204);
// Body byte limit is 512KB (UTF-8), not 512K UTF-16 units
await expectStatus("body over 512KB bytes rejected 413", evUrl, {...validEv, id:"toobig", description:"a".repeat(600000)}, 413);
console.log("ALL WORKER TESTS PASSED");
