from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def test_app_token_is_limited_to_granted_audit_reads_and_authentication_is_verified():
    result = subprocess.run(
        ["node", "-e", r"""
const assert = require("node:assert/strict");
const { generateKeyPairSync, verify } = require("node:crypto");
const { readPermissions, installationPermissions } = require("./scripts/audit_app_permissions.cjs");
assert.deepEqual(readPermissions({
  actions: "read", contents: "write", repository_projects: "write", administration: "none",
}), {metadata: "read", actions: "read", contents: "read"});
assert.throws(() => readPermissions(null), /unavailable/);
assert.throws(() => readPermissions({actions: "admin"}), /Invalid/);
for (const permission of ["administration", "security_events", "vulnerability_alerts"]) {
  assert.throws(() => readPermissions({[permission]: "write"}), /read-only/);
  assert.equal(readPermissions({[permission]: "read"})[permission], "read");
}
for (const access of ["read", "write"]) {
  assert.throws(() => readPermissions({secret_scanning_alerts: access}), /frozen/);
}
assert.deepEqual(readPermissions({secret_scanning_alerts:"none"}), {metadata:"read"});
const keys = generateKeyPairSync("rsa", {modulusLength: 2048});
const privateKey = keys.privateKey.export({type: "pkcs8", format: "pem"});
async function run() {
  let requests = 0;
  const result = await installationPermissions("client-id", privateKey, "styayur", async (url, options) => {
    requests++;
    if (url === "https://api.github.com/app") return {ok:true, json:async()=>({
      id: 3, owner:{login:"styayur"}, permissions:{actions:"read",administration:"read"}
    })};
    assert.equal(url, "https://api.github.com/users/styayur/installation");
    assert.equal(options.method, undefined);
    const jwt = options.headers.Authorization.slice("Bearer ".length);
    const [header, body, signature] = jwt.split(".");
    const claims = JSON.parse(Buffer.from(body, "base64url"));
    assert.equal(claims.iss, "client-id");
    assert.equal(claims.exp - claims.iat, 600);
    assert(verify("RSA-SHA256", Buffer.from(header + "." + body), keys.publicKey, Buffer.from(signature, "base64url")));
    return {ok: true, json: async () => ({
      id: 1, app_id: 3, account: {login: "styayur"}, permissions: {actions: "write", security_events: "read"},
      suspended_at: null,
    })};
  });
  assert.equal(requests, 2);
  assert.equal(result.registration_permissions.administration, "read");
  assert.equal(result.installation_scope, "NOT_SELECTED");
  assert.deepEqual(result.requested_permissions, {metadata: "read", actions: "read", security_events: "read"});
  assert(result.unavailable_read_permissions.includes("vulnerability_alerts"));
  assert(!JSON.stringify(result).includes("PRIVATE KEY"));
  await assert.rejects(installationPermissions("", privateKey, "styayur"), /missing/);
  await assert.rejects(installationPermissions("id", privateKey, "styayur", async () => ({
    ok: false, status: 403,
  })), /HTTP 403/);
  for (const installation of [
    {id: 1, account: {login: "other"}, permissions: {}},
    {id: 1, account: {login: "styayur"}, permissions: {}, suspended_at: "2026-12-03"},
    {id: 1, account: {login: "styayur"}},
  ]) {
    await assert.rejects(installationPermissions("id", privateKey, "styayur", async () => ({
      ok: true, json: async () => installation,
    })));
  }
}
run().catch((error) => { console.error(error); process.exitCode = 1; });
"""],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
