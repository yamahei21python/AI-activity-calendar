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
console.log("ALL WORKER TESTS PASSED");
