import test from "node:test";
import assert from "node:assert/strict";
import { restrictModelInput, normalizeLunaResult, ensureToken } from "./server.mjs";
import { resolveSessionSelection, sessionNotice, renderDebriefHtml, inspectionAriaLabel, savedSessionAriaLabel } from "./ui-model.mjs";

test("model context contains no concealed case key",()=>{
  const safe=restrictModelInput("dialogue",{role:"patient",question:"Prior episodes?",facts:[
    {fact_id:"subjective-prior-episodes",text:"The patient recalls one prior fictional episode.",source:"subjective_report"}
  ]});
  assert.doesNotMatch(JSON.stringify(safe),/reference_key|DX-A|hidden_diagnosis/);
  assert.throws(()=>restrictModelInput("dialogue",{role:"patient",question:"",facts:[
    {fact_id:"secret",text:"DX-A",source:"private"}
  ]}));
  assert.throws(()=>restrictModelInput("explanation",{assessment:{status:"unavailable"}}));
  assert.throws(()=>restrictModelInput("explanation",{assessment:{status:"available",supported_assertions:["DX-A"]},observation:{released_at_ms:9000}}));
  assert.equal(normalizeLunaResult("explanation",'{"text":"DX-A"}').status,"unavailable");
});
test("unapproved assertions and fake diagnosis are rejected",()=>{
  assert.equal(normalizeLunaResult("dialogue",'{"text":"DX-A","fact_refs":[],"subjective_report":true,"uncertainty":true}').status,"unsupported_assertion");
  assert.equal(normalizeLunaResult("dialogue",'{"text":"I remember one prior episode.","fact_refs":["subjective-prior-episodes"],"subjective_report":true}').status,"success");
  assert.equal(normalizeLunaResult("dialogue","not json").status,"invalid_model_output");
});
test("token refresh rotates while active and fails closed on errors",async()=>{
  const s={accessToken:"old",refreshToken:"before",expiresAt:0};
  const t=await ensureToken(s,async()=>({access_token:"new",refresh_token:"after",token_type:"Bearer",expires_in:3600}));
  assert.equal(t,"new");assert.equal(s.refreshToken,"after");
  assert.equal(await ensureToken(s,async()=>{throw Error("unexpected_refresh");}),"new");
  const expired={accessToken:"old",refreshToken:"old",expiresAt:0};
  await assert.rejects(()=>ensureToken(expired,async()=>{throw Error("denied");}),/refresh_blocked/);
});

test("requested session reload never falls through to a different active encounter",()=>{
  const other={target_id:"play-b",status:"active"};
  const result=resolveSessionSelection({projection:other,sessions:[
    {playthrough_id:"play-a",status:"encounter_complete"},
    {playthrough_id:"play-b",status:"active"},
  ]},"play-a");
  assert.deepEqual(result,{projection:null,playId:"",missing:true});
});

test("direct encounter URL restores only its exact saved session",()=>{
  const requested={target_id:"play-a",status:"encounter_complete",elapsed_ms:9000};
  const result=resolveSessionSelection({projection:requested,sessions:[
    {playthrough_id:"play-b",status:"active"},
    {playthrough_id:"play-a",status:"encounter_complete"},
  ]},"play-a");
  assert.deepEqual(result,{projection:requested,playId:"play-a",missing:false});
});

test("initial status describes whether the player has a restored encounter",()=>{
  assert.equal(sessionNotice({projection:{target_id:"play-a"},playId:"play-a",missing:false}),"Encounter restored.");
  assert.equal(sessionNotice({projection:null,playId:"",missing:false}),"Ready: select a fictional patient.");
  assert.equal(sessionNotice({projection:null,playId:"",missing:true}),null);
});

test("no session is selected implicitly when the URL has no encounter",()=>{
  const result=resolveSessionSelection({projection:{target_id:"play-b",status:"active"},sessions:[
    {playthrough_id:"play-b",status:"active"},
  ]},"");
  assert.deepEqual(result,{projection:null,playId:"",missing:false});
});

test("released result controls have investigation-specific accessible names",()=>{
  assert.equal(inspectionAriaLabel("A"),"Inspect released result for investigation A");
  assert.equal(inspectionAriaLabel("T"),"Inspect released result for investigation T");
  assert.notEqual(inspectionAriaLabel("A"),inspectionAriaLabel("T"));
});

test("saved encounter controls remain distinguishable when status and time match",()=>{
  const first=savedSessionAriaLabel("Fixture-A","active","9.0 s",0);
  const second=savedSessionAriaLabel("Fixture-A","active","9.0 s",1);
  assert.match(first,/encounter 1, active, 9\.0 s/);
  assert.match(second,/encounter 2, active, 9\.0 s/);
  assert.notEqual(first,second);
});

test("debrief renders every authority dimension as readable escaped sections",()=>{
  const dimensions={
    diagnostic_accuracy:{status:"correct",leading_diagnosis:"DX-A"},
    differential_quality:{status:"reference_ranked",reference_order:["DX-A","DX-B"]},
    test_selection:{status:"required_tests_selected",required:["A","T"],selected:["A","T"]},
    unnecessary_testing:{status:"none",items:[]},
    interpretation:{status:"supported",evidence_link:"present"},
    explanation:{status:"assessed"},
    reasoning:{evidence_link:"present",uncertainty:"present"},
  };
  const html=renderDebriefHtml({
    submission:{leading_diagnosis:"<script>alert(1)</script>"},
    debrief:{rubric_version:"fixture-rubric-v1",dimensions,key_evidence:[
      {item_id:"A",observation:"point sample = 2",quality:"valid",acquisition_id:"acq-1"}
    ],valid_alternative_reasoning:["DX-B was retained as a valid alternative."],
      uncertainty:{reasoning_discussed:true,reference_limit:"fictional fixture rubric"},interpretation_aids:[]},
    review:{status:"prompted"},
  },9000);
  assert.equal(Object.keys(dimensions).length,7);
  for(const label of ["Diagnostic accuracy","Differential quality","Test selection",
    "Unnecessary testing","Interpretation","Explanation","Reasoning"]){
    assert.match(html,new RegExp(`<h5>${label}</h5>`));
  }
  assert.match(html,/DX-A, DX-B/);
  assert.match(html,/point sample = 2/);
  assert.match(html,/Case quality rating/);
  assert.doesNotMatch(html,/<pre\\b|JSON\\.stringify/);
  assert.match(html,/&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});
