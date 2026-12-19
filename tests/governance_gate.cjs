'use strict';
const assert=require('node:assert/strict');
const {generateKeyPairSync,sign}=require('node:crypto');
const {admit,canonical,digest,configuration}=require('../scripts/governance_gate.cjs');
const {publicKey:key,privateKey}=generateKeyPairSync('ed25519');
const now=1200, head='a'.repeat(40), repository=1433866493, branch='main', executor=12;
const names=['browser','reproducible','quality (ubuntu-latest)','quality (windows-latest)'];
const rules=['pull_request','deletion','non_fast_forward','required_status_checks'].map(type=>({type}));
rules[3].parameters={strict_required_status_checks_policy:true,
  required_status_checks:names.map(context=>({context,integration_id:15368}))};
const rule={id:26763122,source:'styayur/ripple',source_type:'Repository',target:'branch',enforcement:'active',
  updated_at:'2026-12-01T00:00:00Z',conditions:{ref_name:{include:['~DEFAULT_BRANCH'],exclude:[]}},
  current_user_can_bypass:'never',bypass_actors:[],rules};
const e={at:now,repository,branch,rule,version:2,versionAfter:2,effective:rules.map(x=>({...x,ruleset_id:rule.id}))};
const grant={repository,branch,executor,ruleset:rule.id,version:2,configuration:configuration(e).hash,
  bypass:[],kind:'docs',path:'docs/COMMUNITY_READINESS.md',policy:'ii2-ripple-docs-1',start:1190,end:1220,revoked:false};
const operation=digest([repository,3,head,grant.policy]);
const pr={number:3,head,current:head,repository,branch,operation,actor:executor,kind:'docs',
  complete:true,clean:true,trustedWorkflow:true,pendingAutoMerge:false,
  files:[{filename:grant.path,status:'modified'}],checks:names.map(name=>({name,app:{id:15368},
  head_sha:head,conclusion:'success',status:'completed'}))};
const journal={at:now,online:true,halted:false,grantHash:digest(grant),revoked:false,reservation:operation,
  unused:true,remaining:1};
const signature=sign(null,Buffer.from(canonical(grant)),privateKey).toString('base64');
const fixture=()=>({...JSON.parse(JSON.stringify({grant,signature,e,journal,pr,executor})),key});
assert(admit(fixture(),now));
assert(!admit(fixture(),1220));
for(const change of [
  x=>x.pr.current='b'.repeat(40), x=>x.pr.files[0].filename='.github/workflows/write.yml',
  x=>x.pr.checks[0].app.id++, x=>x.journal.revoked=true, x=>x.journal.online=false,
  x=>x.journal.unused=false, x=>x.e.rule.updated_at='changed', x=>x.e.versionAfter++,
  x=>delete x.e.rule.bypass_actors, x=>x.e.rule.bypass_actors.push({}), x=>x.signature='invalid',
  x=>x.journal.halted=true, x=>x.e.at-=61, x=>x.pr.pendingAutoMerge=true, x=>x.executor++,
  x=>x.journal.remaining=0, x=>x.e.effective.pop(), x=>x.pr.checks.pop()
]) {
  const x=fixture();
  change(x);
  assert(!admit(x,now),String(change));
}
