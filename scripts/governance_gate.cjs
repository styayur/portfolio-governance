// Offline owner signature, freshly collected evidence and no merge credential.
'use strict';
const {createHash, verify} = require('node:crypto');
const canonical = o => JSON.stringify(o, (_, v) =>
  v && typeof v === 'object' && !Array.isArray(v) ?
    Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])) : v);
const digest = o => createHash('sha256').update(canonical(o)).digest('hex');
const valid = b => { if (!b) throw Error('incomplete evidence'); };
const fresh = (t, now) => Number.isSafeInteger(t) && t <= now && now-t <= 60;

function configuration(e) {
  const r=e.rule;
  valid(e.repository===1433866493 && e.branch==='main' && r.id===26763122 &&
    r.source==='styayur/ripple' && r.source_type==='Repository' && r.target==='branch' &&
    r.enforcement==='active' && r.updated_at && r.conditions &&
    canonical(r.conditions.ref_name)==='{"exclude":[],"include":["~DEFAULT_BRANCH"]}' &&
    canonical(r.bypass_actors)==='[]' && r.current_user_can_bypass==='never' &&
    Number.isSafeInteger(e.version) && e.version>0 && e.version===e.versionAfter);
  const types=['deletion','non_fast_forward','pull_request','required_status_checks'];
  valid(r.rules.length===4 && types.every(t=>r.rules.some(x=>x.type===t)) &&
    e.effective.length===4 && e.effective.every(x=>x.ruleset_id===r.id));
  for (const x of r.rules) valid(e.effective.some(y=>y.type===x.type &&
    canonical(x.parameters)===canonical(y.parameters)));
  const p=r.rules.find(x=>x.type==='required_status_checks').parameters;
  valid(p.strict_required_status_checks_policy===true && p.required_status_checks.length===4);
  const checks=['browser','reproducible','quality (ubuntu-latest)','quality (windows-latest)'];
  valid(checks.every(name=>p.required_status_checks.some(x=>x.context===name && x.integration_id===15368)));
  const {id,source,source_type,target,enforcement,updated_at,conditions,rules,bypass_actors}=r;
  return {checks,hash:digest({id,source,source_type,target,enforcement,updated_at,conditions,rules,bypass_actors})};
}

// key and executor come from the independent verifier's pinned configuration.
// e and journal are fetched by trusted adapters, never accepted from a PR.
function admit({key,executor,grant,signature,e,journal,pr}, now=Math.floor(Date.now()/1000)) {
  try {
    valid(key.type==='public' && key.asymmetricKeyType==='ed25519' &&
      verify(null,Buffer.from(canonical(grant)),key,Buffer.from(signature,'base64')));
    const {checks,hash}=configuration(e);
    valid(fresh(e.at,now) && fresh(journal.at,now) && journal.online===true &&
      journal.halted===false && journal.grantHash===digest(grant) && journal.revoked===false &&
      journal.reservation===pr.operation && journal.unused===true && journal.remaining>0);
    valid(grant.policy==='ii2-ripple-docs-1' && grant.repository===e.repository &&
      grant.branch===e.branch && grant.ruleset===e.rule.id && grant.version===e.version &&
      grant.configuration===hash && canonical(grant.bypass)==='[]' &&
      grant.revoked===false && Number.isSafeInteger(grant.start) && Number.isSafeInteger(grant.end) &&
      grant.start<=now && now<grant.end && grant.end-grant.start<=3600 &&
      Number.isSafeInteger(executor) && executor>0 && executor===grant.executor && pr.actor===executor);
    valid(grant.kind==='docs' && pr.kind===grant.kind && grant.path==='docs/COMMUNITY_READINESS.md' &&
      pr.files.length===1 && pr.files[0].filename===grant.path && pr.files[0].status==='modified' &&
      !pr.files[0].previous_filename && pr.complete===true && pr.repository===e.repository &&
      pr.branch===e.branch && /^[a-f0-9]{40}$/.test(pr.head) && pr.head===pr.current &&
      pr.clean===true && pr.pendingAutoMerge===false && pr.trustedWorkflow===true &&
      Number.isSafeInteger(pr.number) && pr.number>0 &&
      pr.operation===digest([grant.repository,pr.number,pr.head,grant.policy]));
    for (const name of checks) {
      const rows=pr.checks.filter(x=>x.name===name);
      valid(rows.length===1 && rows[0].app.id===15368 && rows[0].head_sha===pr.head &&
        rows[0].conclusion==='success' && rows[0].status==='completed');
    }
    return true;
  } catch { return false; }
}
module.exports={admit,configuration,canonical,digest};
