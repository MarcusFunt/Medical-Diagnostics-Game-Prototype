import test from "node:test";
import assert from "node:assert/strict";
import { WorkspaceClient } from "./client.mjs";
import { PENDING_KEY } from "../../playable-slice/pending-request.mjs";

const db = "a".repeat(32);
const uuid = "4f28e33d-67ae-4ed8-a3ce-3211b0ea5152";
function storage() {
  const values = new Map();
  return { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key) };
}
const generationIds=["new-clinical","new-anaemia","new-anaemia-varied","new-metabolic","new-multisystem",
  "new-respiratory","new-acid-base","new-practice","new-practice-measured","new-renal","new-cardiac","new-practice-expanded"];
const route = id => ({id,label:"Generate "+id,group:id.startsWith("new-practice")?"practice":"focused",description:"Fictional test route"});
function fixture() {
  let routes=generationIds.map(route);
  let progress;
  let projection = null, loseResponse = false, databaseId = db;
  const requests = [], receipts = new Map();
  async function fetcher(path, options) {
    let data;
    if (path.startsWith("/api/bootstrap")) {
      const selected = new URL(path, "http://localhost").searchParams.get("play");
      data = { status: "ok", database_id: databaseId, csrf: "local",
        catalog: { data: { playable_case_ids: ["Fixture-A"] } },
        ...(routes===undefined?{}:{clinical_generation_routes:routes}),
        ...(progress===undefined?{}:{clinical_progress:progress}),
        sessions: projection ? [{ playthrough_id: "play-1", case_id: "Fixture-A", status: "active", elapsed_ms: 0 }] : [],
        projection: selected === projection?.target_id ? projection : null };
    } else {
      const body = JSON.parse(options.body);
      requests.push({ path, body });
      if (receipts.has(body.command_id)) data = receipts.get(body.command_id);
      else if (path === "/api/start") {
        projection = { target_id: "play-1", revision: 0, elapsed_ms: 0, status: "active",
          data: { case_id: "Fixture-A", orders: {}, released_results: {} } };
        data = { status: "committed", playthrough_id: "play-1", projection };
        receipts.set(body.command_id, data);
      } else if (body.kind === "order_clinical_investigation" && body.payload?.test_id === "unsupported-assertion") {
        data = { receipt: { status: "not_modeled" }, projection };
        receipts.set(body.command_id, data);
      } else {
        projection = { ...projection, revision: projection.revision + 1 };
        data = { receipt: { status: "committed" }, projection };
        receipts.set(body.command_id, data);
      }
      if (loseResponse) { loseResponse = false; throw Error("connection lost"); }
    }
    return { ok: true, json: async () => structuredClone(data) };
  }
  return { fetcher, requests, setRoutes: value => { routes=value; }, setProgress:value=>{progress=value;}, loseNext: () => { loseResponse = true; }, changeDatabase: () => { databaseId = "b".repeat(32); } };
}
const make = (server, store, id = uuid) => new WorkspaceClient({ fetcher: server.fetcher, storage: store, uuid: () => id });

test("lost response survives reload and retries the same command identity", async () => {
  const server = fixture(), store = storage();
  const first = make(server, store);
  await first.initialize();
  assert.equal(await first.start("Fixture-A"), true);
  const secondId = "e91d6ad1-90c4-48b6-9cc3-a1f130da0351";
  const second = make(server, store, secondId);
  await second.initialize("play-1");
  server.loseNext();
  assert.equal(await second.command("wait", { duration_ms: 1000 }), false);
  assert.equal(second.getSnapshot().pending, true);
  assert.ok(store.getItem(PENDING_KEY));
  assert.equal(await second.command("wait", { duration_ms: 5000 }), false);
  const restored = make(server, store);
  await restored.initialize();
  assert.equal(restored.getSnapshot().projection.revision, 1);
  assert.equal(await restored.retry(), true);
  assert.deepEqual(server.requests[1], server.requests[2]);
  assert.equal(restored.getSnapshot().projection.revision, 1);
  assert.equal(store.getItem(PENDING_KEY), null);
});

test("a request for a replaced database cannot be sent", async () => {
  const server = fixture(), store = storage(), client = make(server, store);
  await client.initialize();
  server.loseNext();
  await client.start("Fixture-A");
  server.changeDatabase();
  const restored = make(server, store);
  await restored.initialize();
  assert.equal(restored.getSnapshot().issue, "different_database");
  assert.equal(await restored.retry(), false);
  assert.equal(server.requests.length, 1);
  restored.discard();
  assert.equal(store.getItem(PENDING_KEY), null);
});

test("unreadable and unavailable storage block mutations", async () => {
  const server = fixture(), store = storage();
  store.setItem(PENDING_KEY, "{");
  const client = make(server, store);
  await client.initialize();
  assert.equal(client.getSnapshot().issue, "unreadable");
  assert.equal(await client.start("Fixture-A"), false);
  client.discard();
  assert.equal(client.canAct(), true);
  const blocked = make(server, { ...store, setItem() { throw Error("quota"); } });
  await blocked.initialize();
  assert.equal(await blocked.start("Fixture-A"), false);
  assert.equal(blocked.getSnapshot().issue, "storage_unavailable");
  assert.equal(server.requests.length, 0);
});

test("selecting a missing encounter never selects another one", async () => {
  const server = fixture(), store = storage(), client = make(server, store);
  await client.initialize();
  await client.start("Fixture-A");
  await client.select("unknown");
  assert.equal(client.getSnapshot().projection, null);
  assert.match(client.getSnapshot().message, /not found/);
});

test("a definitive missing encounter clears the pending request and refreshes the list", async () => {
  const server = fixture(), store = storage();
  let missing = false;
  const fetcher = async (path, options) => {
    if (path === "/api/action") {
      missing = true;
      return { ok: true, json: async () => ({ status: "not_found" }) };
    }
    const response = await server.fetcher(path, options);
    if (!missing || !path.startsWith("/api/bootstrap")) return response;
    const data = await response.json();
    return { ok: true, json: async () => ({ ...data, projection: null, sessions: [] }) };
  };
  const client = new WorkspaceClient({ fetcher, storage: store, uuid: () => uuid });
  await client.initialize();
  await client.start("Fixture-A");
  assert.equal(await client.command("wait", { duration_ms: 1000 }), false);
  assert.equal(client.getSnapshot().pending, false);
  assert.equal(client.getSnapshot().projection, null);
  assert.deepEqual(client.getSnapshot().sessions, []);
  assert.equal(store.getItem(PENDING_KEY), null);
  assert.match(client.getSnapshot().message, /not_found/);
  assert.equal(client.canAct(), true);
});

test("an ambiguous server response retains the same pending request", async () => {
  const server = fixture(), store = storage();
  const fetcher = async (path, options) => path === "/api/action"
    ? { ok: true, json: async () => ({ status: "internal_error" }) }
    : server.fetcher(path, options);
  const client = new WorkspaceClient({ fetcher, storage: store, uuid: () => uuid });
  await client.initialize();
  await client.start("Fixture-A");
  await client.command("wait", { duration_ms: 1000 });
  const pending = store.getItem(PENDING_KEY);
  assert.ok(pending);
  assert.equal(await client.retry(), false);
  assert.equal(store.getItem(PENDING_KEY), pending);
  assert.equal(client.getSnapshot().pending, true);
});

test("a blocked encounter cannot send commands and still permits navigation", async () => {
  const server = fixture(), store = storage();
  let blocked = false;
  const fetcher = async (path, options) => {
    const response = await server.fetcher(path, options);
    if (!blocked || !path.startsWith("/api/bootstrap")) return response;
    const state = await response.json();
    return { ok: true, json: async () => ({ ...state, projection: state.projection &&
      { ...state.projection, status: "restore_blocked", data: { continuation_status: "restore_blocked" } } }) };
  };
  const client = new WorkspaceClient({ fetcher, storage: store, uuid: () => uuid });
  await client.initialize();
  await client.start("Fixture-A");
  blocked = true;
  await client.select("play-1");
  const count = server.requests.length;
  assert.equal(await client.command("wait", { duration_ms: 1000 }), false);
  assert.equal(server.requests.length, count);
  assert.equal(client.canAct(), true);
  assert.equal(store.getItem(PENDING_KEY), null);
});

test("a blocked replay retains the original request and reports an uncertain outcome", async () => {
  const server = fixture(), store = storage();
  let blockReplay = false;
  const fetcher = async (path, options) => {
    if (path === "/api/action" && blockReplay)
      return { ok: true, json: async () => ({ receipt: { status: "restore_blocked" } }) };
    return server.fetcher(path, options);
  };
  const client = new WorkspaceClient({ fetcher, storage: store, uuid: () => uuid });
  await client.initialize();
  await client.start("Fixture-A");
  server.loseNext();
  await client.command("wait", { duration_ms: 1000 });
  const original = store.getItem(PENDING_KEY);
  blockReplay = true;
  assert.equal(await client.retry(), false);
  assert.equal(store.getItem(PENDING_KEY), original);
  assert.equal(client.getSnapshot().pending, true);
  assert.match(client.getSnapshot().message, /uncertain|blocked/i);
});

test("a reviewed submission cannot use a newer encounter revision", async () => {
  const server = fixture(), store = storage();
  const client = new WorkspaceClient({ fetcher: server.fetcher, storage: store, uuid: () => crypto.randomUUID() });
  await client.initialize();
  await client.start("Fixture-A");
  const reviewed = { databaseId: db, playthroughId: "play-1", revision: 0 };
  await client.command("wait", { duration_ms: 1000 });
  assert.equal(client.getSnapshot().projection.revision, 1);
  const count = server.requests.length;
  assert.equal(await client.command("submit_diagnosis", {
    leading_diagnosis: "DX-A", differential: ["DX-A"], reasoning: "reviewed",
  }, reviewed), false);
  assert.equal(server.requests.length, count);
  assert.equal(client.getSnapshot().pending, false);
});

test("native monitor previews reject stale or unbound signals without changing client state", async () => {
  const projection = { target_id: "play-1", revision: 3, elapsed_ms: 41 };
  let reply = { status: "available", revision: 2, manifest: {
    sampling: { start_ms: 40, sample_rate_hz: 50 }, shape: [200, 4],
    channels: ["arterial-pressure", "lead-iii", "heart-rate", "heart-rhythm"].map(code => ({ code })),
  } };
  const client = new WorkspaceClient({ fetcher: async () => ({ ok: true, json: async () => reply }),
    storage: storage(), uuid: () => uuid });
  await assert.rejects(() => client.monitorPreview(projection), /stale/);
  reply.revision = 3;
  reply.manifest.sampling.start_ms = 20;
  await assert.rejects(() => client.monitorPreview(projection), /stale/);
  assert.equal(client.getSnapshot().projection, null);
});

test("new anaemia assessments use the same recoverable start flow", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-anaemia"), true);
  assert.equal(server.requests[0].path, "/api/start");
  assert.equal(server.requests[0].body.case_id, "new-anaemia");
  assert.equal(await client.start("unrecognized-case"), false);
});

test("varied anaemia uses an explicit recoverable start route", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-anaemia-varied"), true);
  assert.equal(server.requests[0].path, "/api/start");
  assert.equal(server.requests[0].body.case_id, "new-anaemia-varied");
});

test("metabolic assessments have their own recoverable start route", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-metabolic"), true);
  assert.equal(server.requests[0].path, "/api/start");
  assert.equal(server.requests[0].body.case_id, "new-metabolic");
});

test("mixed-system assessments use their own recoverable start route", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-multisystem"), true);
  assert.equal(server.requests[0].path, "/api/start");
  assert.equal(server.requests[0].body.case_id, "new-multisystem");
});

test("respiratory assessments have a separate recoverable start route", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-respiratory"), true);
  assert.equal(server.requests[0].path, "/api/start");
  assert.equal(server.requests[0].body.case_id, "new-respiratory");
});

test("acid-base assessments have a separate recoverable start route", async () => {
  const server = fixture(), client = make(server, storage());
  await client.initialize();
  assert.equal(await client.start("new-acid-base"),true);
  assert.equal(server.requests[0].body.case_id,"new-acid-base");
});

test("mixed practice has a recoverable start route", async () => {
  const server=fixture(), client=make(server,storage());
  await client.initialize();
  assert.equal(await client.start("new-practice"),true);
  assert.equal(server.requests[0].body.case_id,"new-practice");
});

test("measured mixed practice has an explicit recoverable start route", async () => {
  const server=fixture(), client=make(server,storage());
  await client.initialize();
  assert.equal(await client.start("new-practice-measured"),true);
  assert.equal(server.requests[0].body.case_id,"new-practice-measured");
});

test("renal assessment has an explicit recoverable start route", async () => {
  const server=fixture(), client=make(server,storage());
  await client.initialize();
  assert.equal(await client.start("new-renal"),true);
  assert.equal(server.requests[0].body.case_id,"new-renal");
});

test("cardiac assessment has an explicit recoverable start route", async () => {
  const server=fixture(), client=make(server,storage());
  await client.initialize();
  assert.equal(await client.start("new-cardiac"),true);
  assert.equal(server.requests[0].body.case_id,"new-cardiac");
});

test("expanded practice has a distinct recoverable launch route", async () => {
  const server=fixture(), client=make(server,storage());
  await client.initialize();
  assert.equal(await client.start("new-practice-expanded"),true);
  assert.equal(server.requests[0].body.case_id,"new-practice-expanded");
});

test("optional progress readback refreshes without blocking an ordinary game when unavailable",async()=>{
  const server=fixture(),client=make(server,storage());
  const metrics={completed:0,diagnostic_accuracy:{correct:0,appropriate_uncertainty:0,partial:0,incorrect:0,not_assessed:0},
    evidence_binding:{supported:0,partial:0,insufficient:0,none_cited:0,not_assessed:0},
    test_selection:{core_released:0,incomplete:0,not_assessed:0}};
  const summary={schema:"clinical-learning-progress/1",counts:{active_clinical:1,restore_blocked:0,engineering:0},
    overall:metrics,by_family:[],by_practice:[]};
  server.setProgress(summary);
  await client.initialize();
  assert.deepEqual(client.getSnapshot().clinicalProgress,summary);
  server.setProgress({...summary,overall:{...metrics,completed:3}});
  assert.equal(await client.refresh(),true);
  assert.equal(client.getSnapshot().clinicalProgress,null);
  assert.equal(client.canAct(),true);
  assert.equal(await client.start("Fixture-A"),true);
  assert.equal(client.getSnapshot().clinicalProgress,null);
});

test("generation routes are received from the authority, not a local hardcoded list", async()=>{
  const server=fixture(),client=make(server,storage());
  server.setRoutes([route("new-unseen-test")]);
  await client.initialize();
  assert.deepEqual(client.getSnapshot().generationRoutes,[route("new-unseen-test")]);
  assert.equal(await client.start("new-cardiac"),false);
  assert.equal(await client.start("new-unseen-test","waveform-1"),false);
  assert.equal(server.requests.length,0);
  assert.equal(await client.start("new-unseen-test"),true);
  assert.equal(server.requests[0].body.case_id,"new-unseen-test");
  server.setRoutes([]);
  assert.equal(await client.refresh(),true);
  assert.deepEqual(client.getSnapshot().generationRoutes,[]);
  assert.equal(await client.start("new-unseen-test"),false);
});

test("older server without a generation manifest still permits saved case navigation", async()=>{
  const server=fixture(),client=make(server,storage());
  server.setRoutes(undefined);
  await client.initialize();
  assert.deepEqual(client.getSnapshot().generationRoutes,[]);
  assert.equal(await client.start("new-cardiac"),false);
  assert.equal(await client.start("Fixture-A"),true);
});

test("malformed route manifest is rejected rather than silently used", async()=>{
  for(const manifest of [[route("new-cardiac"),route("new-cardiac")],
    [{...route("new-cardiac"),seed:42}],[route("invalid")],null,[{...route("new-cardiac"),group:"something"}]]) {
    const server=fixture(),client=make(server,storage());
    server.setRoutes(manifest);
    await client.initialize();
    assert.equal(client.getSnapshot().phase,"error");
    assert.equal(await client.start("Fixture-A"),false);
    assert.equal(server.requests.length,0);
  }
});

test("interrupted generated start keeps exact request identity when manifest changes", async()=>{
  const server=fixture(),store=storage(),client=make(server,store);
  await client.initialize();
  server.loseNext();
  assert.equal(await client.start("new-cardiac"),false);
  assert.ok(store.getItem(PENDING_KEY));
  server.setRoutes([]);
  const restored=make(server,store);
  await restored.initialize();
  assert.equal(restored.getSnapshot().pending,true);
  assert.equal(await restored.retry(),true);
  assert.deepEqual(server.requests[0],server.requests[1]);
  assert.equal(store.getItem(PENDING_KEY),null);
});

test("committed action with malformed or absent refreshed clinical projection retains exact pending request",async()=>{
  for (const corruption of ["malformed","missing","stale","blocked","wrong-target","orphan-report","nested-private-field"]) {
    const server=fixture(),store=storage();
    let mode="";
    const fetcher=async(path,options)=>{
      const response=await server.fetcher(path,options);
      const state=await response.json();
      if(path==="/api/action"&&state.receipt?.status==="committed")
        return {ok:true,json:async()=>({...state,receipt:{...state.receipt,revision:state.projection.revision, target_id:mode==="wrong-target"?"other":state.projection.target_id}})};
      if(path.startsWith("/api/bootstrap")&&mode&&state.projection){
        const p=state.projection;
        if(mode==="malformed") p.data.clinical={evidence:null};
        if(mode==="orphan-report"||mode==="nested-private-field"){
          const vitals={temperature_c:36.8,respiratory_rate:16,spo2_percent:98,heart_rate:80,blood_pressure:"115/74"};
          const item={id:"synthetic-result",kind:"investigation",label:"Chemistry panel",source_ms:0,at_ms:0,
            sha256:"a".repeat(64),body:{measurements:[{name:"Synthetic marker",value:1,unit:"1",reference:"illustrative"}]}};
          p.data.clinical={presentation:{age:50,sex:"female",chief_complaint:"Tiredness",setting:"Fictional",initial_vitals:vitals},current_vitals:vitals,
            exams:[],investigations:[{id:"chemistry",label:"Chemistry panel"}],diagnosis_catalog:[{id:"fictional-label",label:"Fictional conclusion"}],orders:[],evidence:[item]};
          if(mode==="nested-private-field"){
            p.data.clinical.orders=[{order_id:"order-1",test_id:"chemistry",status:"released",ordered_at_ms:0,release_at_ms:0,evidence_id:item.id}];
            item.body.truth={marker:"private"};
          }
        }
        if(mode==="missing") state.projection=null;
        if(mode==="stale") p.revision--;
        if(mode==="blocked") state.projection={...p,status:"restore_blocked",data:{continuation_status:"restore_blocked"}};
      }
      return {ok:true,json:async()=>state};
    };
    const client=new WorkspaceClient({fetcher,storage:store,uuid:()=>crypto.randomUUID()});
    await client.initialize();
    assert.equal(await client.start("Fixture-A"),true);
    mode=corruption;
    assert.equal(await client.command("wait",{duration_ms:1000}),false,corruption);
    const pending=store.getItem(PENDING_KEY);
    assert.ok(pending,corruption);
    assert.equal(client.getSnapshot().pending,true,corruption);
    assert.equal(await client.command("wait",{duration_ms:5000}),false);
    if(corruption==="blocked") assert.equal(client.getSnapshot().issue,"restore_blocked");
    mode="";
    assert.equal(await client.retry(),true,corruption);
    assert.deepEqual(server.requests[1],server.requests[2]);
    assert.equal(client.getSnapshot().projection.revision,1);
    assert.equal(store.getItem(PENDING_KEY),null);
  }
});

test("committed start without confirmed encounter stays replayable",async()=>{
  const server=fixture(),store=storage();
  let missing=true;
  const fetcher=async(path,options)=>{
    const response=await server.fetcher(path,options),data=await response.json();
    if(path.startsWith("/api/bootstrap")&&missing) data.projection=null;
    return {ok:true,json:async()=>data};
  };
  const client=new WorkspaceClient({fetcher,storage:store,uuid:()=>uuid});
  await client.initialize();
  assert.equal(await client.start("Fixture-A"),false);
  assert.ok(store.getItem(PENDING_KEY));
  assert.equal(client.getSnapshot().pending,true);
  missing=false;
  assert.equal(await client.retry(),true);
  assert.deepEqual(server.requests[0],server.requests[1]);
  assert.equal(client.getSnapshot().projection.target_id,"play-1");
  assert.equal(store.getItem(PENDING_KEY),null);
});


test("explicit unmodeled investigation leaves no false observation or pending request", async () => {
  const server=fixture(),store=storage(),first=make(server,store);
  await first.initialize();assert.equal(await first.start("Fixture-A"),true);
  const client=make(server,store,"e91d6ad1-90c4-48b6-9cc3-a1f130da0351");
  await client.initialize("play-1");
  const before=client.getSnapshot().projection;
  assert.equal(await client.command("order_clinical_investigation",{test_id:"unsupported-assertion"}),false);
  assert.deepEqual(client.getSnapshot().projection,before);
  assert.equal(store.getItem(PENDING_KEY),null);
  assert.equal(client.canAct(),true);
  assert.match(client.getSnapshot().message,/not modeled.*no result/i);
});


test("retired model encounters remain navigable and cannot issue commands", async () => {
  const server = fixture(), store = storage();
  const client = make(server, store);
  await client.initialize();
  assert.equal(await client.start("Fixture-A"), true);
  let retired = true;
  const fetcher = async (path, options) => {
    const response = await server.fetcher(path, options);
    if (!retired || !path.startsWith("/api/bootstrap")) return response;
    const data = await response.json();
    if (data.projection) data.projection = {target_id:"play-1",revision:0,elapsed_ms:0,
      status:"unsupported_model_version",data:{continuation_status:"unsupported_model_version"}};
    return {ok:true,json:async()=>data};
  };
  const restored = new WorkspaceClient({fetcher,storage:store,uuid:()=>uuid});
  await restored.initialize("play-1");
  assert.equal(restored.getSnapshot().projection.status, "unsupported_model_version");
  assert.equal(await restored.command("wait",{duration_ms:1000}), false);
  assert.equal(server.requests.length, 1);
  assert.equal(await restored.select(""), true);
  assert.equal(restored.getSnapshot().projection, null);
});

test("retired-model command responses retain the pending request for review", async () => {
  const server = fixture(), store = storage();
  let retireAction = false;
  const fetcher = async (path, options) => {
    if (retireAction && path === "/api/action")
      return {ok:true,json:async()=>({receipt:{status:"unsupported_model_version"}})};
    return server.fetcher(path,options);
  };
  const client = new WorkspaceClient({fetcher,storage:store,uuid:()=>uuid});
  await client.initialize();
  assert.equal(await client.start("Fixture-A"), true);
  retireAction = true;
  assert.equal(await client.command("wait",{duration_ms:1000}), false);
  assert.equal(client.getSnapshot().issue, "restore_blocked");
  assert.equal(client.getSnapshot().pending, true);
  assert.ok(store.getItem(PENDING_KEY));
});
