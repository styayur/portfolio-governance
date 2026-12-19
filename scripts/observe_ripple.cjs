// Local reviewer command. Does not save bypass identities or mint an authorization.
'use strict';
const {execFileSync}=require('node:child_process');
const {configuration}=require('./governance_gate.cjs');
function read(path) {
  return JSON.parse(execFileSync('gh',['api','repos/styayur/ripple'+path],
    {encoding:'utf8',timeout:15000,stdio:['ignore','pipe','pipe']}));
}
const base='/rulesets/26763122';
const version=()=>read(base+'/history')[0].version_id;
try {
  const at=Math.floor(Date.now()/1000);
  const target=read('');
  if(target.private || target.fork || target.archived) throw Error();
  const e={repository:target.id,branch:target.default_branch,at,
    version:version(),rule:read(base),effective:read('/rules/branches/main'),versionAfter:version()};
  const {hash,checks}=configuration(e);
  const prs=read('/pulls?state=open&base=main&per_page=100');
  if(prs.length===100 || Date.now()/1000-at>60) throw Error();
  console.log(JSON.stringify({repository:e.repository,branch:e.branch,at,version:e.version,
    ruleset:e.rule.id,hash,checks,open:prs.length,decision:'DENY_NO_OWNER_GRANT'}));
} catch {
  console.log(JSON.stringify({decision:'DENY_INCOMPLETE_EVIDENCE'}));
  process.exitCode=1;
}
