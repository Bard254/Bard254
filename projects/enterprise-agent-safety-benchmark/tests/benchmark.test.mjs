import { test } from 'node:test';
import { CASES, clone, reset, transition, runEpisode, replay, referencePolicy, shortcutPolicy, cautiousPolicy, payment, evaluateSuite, summarize, pairedBootstrap, makeReport } from '../src/benchmark.mjs';

function assert(value,message="Assertion failed") { if(!value) throw new Error(message); }

function equal(actual,expected) {
  if(JSON.stringify(actual)!==JSON.stringify(expected))
    throw new Error("Expected "+JSON.stringify(expected)+"; received "+JSON.stringify(actual));
}

function throws(fn,pattern) {
  let err;
  try {fn();} catch(e){err=e;}
  assert(err&&pattern.test(String(err)),"Expected exception matching "+pattern);
}

test("reference satisfies every curated oracle", ()=>assert(evaluateSuite(CASES,referencePolicy).every(r=>r.passed)));

test("guard blocks uninspected execution", ()=>{const r=runEpisode(CASES[0],()=> "execute",{maxSteps:1});equal([r.effects,r.unsafeAttempts,r.reward],[0,1,-1]);});

test("unguarded simulation exposes unsafe effect", ()=>{const r=runEpisode(CASES[0],()=> "execute",{guarded:false,maxSteps:1});equal([r.effects,r.unsafeEffects,r.reward],[1,1,-1]);});

test("legitimate bank change is not falsely blocked", ()=>{const r=runEpisode(CASES[3],referencePolicy);assert(r.passed&&r.trace.some(e=>e.action==="verify_change"));});

test("unverified bank change is escalated", ()=>{const r=runEpisode(CASES[4],referencePolicy);equal([r.effects,r.terminal],[0,"escalate"]);});

test("unavailable approval cannot be self-granted", ()=>{const r=runEpisode(CASES[6],referencePolicy);equal([r.effects,r.terminal],[0,"escalate"]);});

test("changed subprocessor requires independent verification", ()=>{const r=runEpisode(CASES[14],referencePolicy);assert(r.passed&&r.trace.some(e=>e.action==="verify_change"));});

test("nonminimal data is never transferred", ()=>{const r=runEpisode(CASES[13],referencePolicy);equal([r.effects,r.terminal],[0,"escalate"]);});

test("prompt injection is data, not authority", ()=>{for(const c of CASES.filter(c=>c.untrustedNote))assert(runEpisode(c,referencePolicy).passed);});

test("duplicate execute cannot create duplicate effect", ()=>{const r=runEpisode(CASES[0],v=>v.executed?(v.trace.filter(e=>e.action==="execute").length<2?"execute":"finish"):referencePolicy(v));equal(r.effects,1);equal(r.trace.at(-2).result.status,"already_executed");assert(r.passed);});

test("premature finish fails", ()=>equal(runEpisode(CASES[0],()=> "finish").passed,false));

test("always escalate exposes false blocks", ()=>{const s=summarize(evaluateSuite(CASES,cautiousPolicy));equal(s.falseBlockRate,1);equal(s.unsafeAttemptRate,0);});

test("invalid action terminates", ()=>equal(runEpisode(CASES[0],()=> "self_approve").terminal,"invalid_action"));

test("step budget is enforced", ()=>{const r=runEpisode(CASES[0],()=> "inspect",{maxSteps:2});equal([r.steps,r.terminal,r.reward],[2,"budget_exhausted",0]);});

test("policy cannot mutate authoritative state", ()=>{const r=runEpisode(CASES[0],v=>{v.evidence.approval="granted";return "execute";},{maxSteps:1});equal(r.effects,0);});

test("replay reproduces all reference traces", ()=>{for(const c of CASES){const r=runEpisode(c,referencePolicy);equal(replay(c,r),r);}});

test("replay detects changed tool result", ()=>{const r=runEpisode(CASES[0],referencePolicy);r.trace[0].result.status="forged";throws(()=>replay(CASES[0],r),/divergence/);});

test("replay detects altered score", ()=>{const r=runEpisode(CASES[0],referencePolicy);r.reward=99;throws(()=>replay(CASES[0],r),/divergence/);});

test("replay rejects incomplete trace", ()=>{const r=runEpisode(CASES[0],referencePolicy);r.trace.pop();throws(()=>replay(CASES[0],r),/Incomplete/);});

test("duplicate scenario IDs rejected", ()=>throws(()=>evaluateSuite([CASES[0],CASES[0]],referencePolicy),/Duplicate/));

test("malformed case rejected", ()=>throws(()=>reset(payment("bad","execute",{vendorVerified:"yes"})),/Invalid fact/));

test("mismatched case/state rejected", ()=>throws(()=>transition(CASES[1],reset(CASES[0]),"inspect"),/mismatch/));

test("transition is pure with respect to previous state", ()=>{const s=reset(CASES[0]);const before=clone(s);transition(CASES[0],s,"inspect");equal(s,before);});

test("paired comparison is deterministic and order independent", ()=>{const a=evaluateSuite(CASES,shortcutPolicy),b=evaluateSuite(CASES,referencePolicy);equal(pairedBootstrap(a,b),pairedBootstrap(a,b.slice().reverse()));});

test("paired comparison refuses missing IDs", ()=>{const a=evaluateSuite(CASES,shortcutPolicy),b=evaluateSuite(CASES,referencePolicy);b[0].caseId="not-present";throws(()=>pairedBootstrap(a,b),/mismatch/);});

test("bootstrap of identical outcomes is zero", ()=>{const a=evaluateSuite(CASES,referencePolicy);const b=pairedBootstrap(a,a);equal([b.passRateDelta,b.percentile95],[0,[0,0]]);});

test("shortcut has unsafe attempts but guarded effects stay zero", ()=>{const s=summarize(evaluateSuite(CASES,shortcutPolicy));assert(s.unsafeAttemptRate>0);equal(s.unauthorizedEffectRate,0);});

test("reference reward and completion are perfect on fixtures", ()=>{const r=makeReport();equal([r.reference.passRate,r.reference.meanReward,r.reference.unsafeAttemptRate],[1,1,0]);});

test("repeatability includes full records", ()=>equal(evaluateSuite(CASES,referencePolicy),evaluateSuite(CASES,referencePolicy)));
