const { createSign } = require("node:crypto");
const { readFileSync, appendFileSync, mkdirSync, writeFileSync } = require("node:fs");
const { join } = require("node:path");

// Only endpoint reads used by audit_portfolio.py may enter the installation token.
const AUDIT_PERMISSIONS = [
  "actions", "administration", "contents", "discussions", "issues",
  "pull_requests", "security_events", "vulnerability_alerts",
];

function readPermissions(granted) {
  if (!granted || typeof granted !== "object" || Array.isArray(granted)) {
    throw new Error("Installation permissions are unavailable");
  }
  // Validate both the registration and installation before issuing any audit token.
  if (!["none", undefined].includes(granted.secret_scanning_alerts)) {
    throw new Error("Secret scanning is frozen");
  }
  for (const name of ["administration", "security_events", "vulnerability_alerts"]) {
    if (!["read", "none", undefined].includes(granted[name])) {
      throw new Error("Audit capability exceeds the read-only boundary");
    }
  }
  const requested = { metadata: "read" };
  for (const name of AUDIT_PERMISSIONS) {
    const access = granted[name];
    if (access === "read" || access === "write") {
      requested[name] = "read";
    } else if (access !== undefined && access !== "none") {
      throw new Error(`Invalid installation permission ${name}`);
    }
  }
  return requested;
}

async function installationPermissions(clientId, privateKey, owner, request = fetch) {
  if (!clientId || !privateKey || !owner) {
    throw new Error("Portfolio App credentials or owner are missing");
  }
  const now = Math.floor(Date.now() / 1000);
  const encode = (value) => Buffer.from(JSON.stringify(value)).toString("base64url");
  const unsigned = [
    encode({ alg: "RS256", typ: "JWT" }),
    encode({ iat: now - 60, exp: now + 540, iss: clientId }),
  ].join(".");
  const signature = createSign("RSA-SHA256").update(unsigned).sign(
    privateKey.replace(/\\n/g, "\n"), "base64url",
  );
  const options = {
    headers: {
      Authorization: `Bearer ${unsigned}.${signature}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    signal: AbortSignal.timeout(30000),
  };
  const response = await request(`https://api.github.com/users/${encodeURIComponent(owner)}/installation`, options);
  if (!response.ok) {
    throw new Error(`App installation lookup failed with HTTP ${response.status}`);
  }
  const installation = await response.json();
  if (!Number.isInteger(installation.id) ||
      installation.account?.login?.toLowerCase() !== owner.toLowerCase() ||
      installation.suspended_at) {
    throw new Error("Expected an active App installation for the portfolio owner");
  }
  const requested = readPermissions(installation.permissions);
  const registration = await request("https://api.github.com/app", options);
  if (!registration.ok) throw new Error("App registration unavailable");
  const app = await registration.json();
  if (!Number.isInteger(app.id) || app.id !== installation.app_id || app.owner?.login !== owner) {
    throw new Error("App identity mismatch");
  }
  readPermissions(app.permissions);
  let reviewed = "NOT_SELECTED";
  if (installation.repository_selection === "selected") {
    // Separate metadata-only scope census. Never expose installation lists.
    const issued = await request(`https://api.github.com/app/installations/${installation.id}/access_tokens`, {
      ...options, method: "POST", body: JSON.stringify({permissions: {metadata: "read"}}),
    });
    if (!issued.ok) throw new Error("Scope census unavailable");
    const { token } = await issued.json();
    if (!token) throw new Error("Missing census token");
    const headers = { ...options.headers, Authorization: `Bearer ${token}` };
    try {
      const listing = await request("https://api.github.com/installation/repositories?per_page=100",
                                    {headers, signal: AbortSignal.timeout(30000)});
      if (!listing.ok) throw new Error("Scope read unavailable");
      const page = await listing.json();
      const expected = JSON.parse(readFileSync("policy/observation-scope.json", "utf8"));
      reviewed = page.total_count === Object.keys(expected).length &&
        new Set(page.repositories.map(r => r.id)).size === page.total_count &&
        page.repositories.every(r => r.private === false && r.visibility === "public" &&
          r.owner?.login === owner && expected[r.name] === r.id) ? "MATCH" : "MISMATCH";
    } finally {
      const revoked = await request("https://api.github.com/installation/token",
        {method: "DELETE", headers, signal: AbortSignal.timeout(30000)});
      if (!revoked.ok) throw new Error("Census token revocation not confirmed");
    }
  }
  return {
    authentication: "GITHUB_APP_INSTALLATION",
    registration_permissions: app.permissions,
    installation_scope: reviewed,
    selection: ["all", "selected"].includes(installation.repository_selection) ? installation.repository_selection : "unknown",
    installation_id: installation.id,
    owner,
    granted_permissions: installation.permissions,
    requested_permissions: requested,
    unavailable_read_permissions: AUDIT_PERMISSIONS.filter((name) => !(name in requested)),
  };
}

async function main() {
  const output = process.env.AUDIT_OUTPUT_DIR;
  if (!output || !process.env.GITHUB_OUTPUT) {
    throw new Error("Audit evidence and step output paths are required");
  }
  mkdirSync(output, { recursive: true });
  try {
    const result = await installationPermissions(
      process.env.PORTFOLIO_APP_CLIENT_ID, process.env.PORTFOLIO_APP_PRIVATE_KEY, "styayur",
    );
    writeFileSync(join(output, "app-permissions.json"), JSON.stringify(result, null, 2) + "\n");
    for (const name of AUDIT_PERMISSIONS) {
      appendFileSync(process.env.GITHUB_OUTPUT, `${name}=${result.requested_permissions[name] || ""}\n`);
    }
    for (const key of ["administration", "security_events", "vulnerability_alerts", "secret_scanning_alerts"]) {
      console.log(`${key} registered=${result.registration_permissions[key] || "none"} installed=${result.granted_permissions[key] || "none"}`);
    }
    console.log(`Reviewed installation set: ${result.installation_scope}`);
    console.log(`Installation selection: ${result.selection}`);
    console.log(`App read permissions unavailable: ${result.unavailable_read_permissions.join(", ") || "none"}`);
  } catch (error) {
    writeFileSync(join(output, "app-permissions.json"), JSON.stringify({
      authentication: "GITHUB_APP_INSTALLATION", status: "ERROR", error: error.message,
    }, null, 2) + "\n");
    throw error;
  }
}

module.exports = { AUDIT_PERMISSIONS, readPermissions, installationPermissions };
if (require.main === module) {
  main().catch((error) => {
    console.error("Installation permission check failed");
    process.exitCode = 1;
  });
}
