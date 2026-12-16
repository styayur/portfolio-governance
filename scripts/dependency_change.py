"""Verify one signed Dependabot commit using immutable Git objects, without a checkout."""
from __future__ import annotations

import base64
import hashlib
import re
import time
import tomllib

from audit_portfolio import gh_json, is_error

BOT = (49699333, "dependabot[bot]", "Bot")
SHA = re.compile(r"[0-9a-f]{40}")
VERSION = r"(?:0|[1-9][0-9]{0,7})"
TRIPLE = rf"{VERSION}\.{VERSION}\.{VERSION}"
BUMP = re.compile(
    rf"(?:(?:build|chore)\(deps(?:-dev)?\): )?(?:bump|update) ([\w@/.-]+) "
    rf"from ({TRIPLE}) to ({TRIPLE})", re.IGNORECASE | re.ASCII,
)
TOOLCHAIN = {"cargo", "node", "npm", "pnpm", "python", "rust", "rustup", "uv", "vite"}


def read(path, **options):
    """Retry only transient read errors. Never reuse a partial set of pages."""
    for attempt in range(3):
        data = gh_json([path], **options)
        if not is_error(data) or data.get("_category") not in {"TRANSPORT", "SERVICE", "TIMEOUT"}:
            return data
        if attempt < 2:
            time.sleep(attempt + 1)
    return data


def dependabot(actor):
    return isinstance(actor, dict) and tuple(actor.get(k) for k in ("id", "login", "type")) == BOT


def classify(pr, files, pilot):
    """Routing only. A patch still requires a full blob comparison."""
    if not dependabot(pr.get("user")):
        return "unknown"
    paths = {path for change in files for path in
             (change.get("filename"), change.get("previous_filename")) if path}
    if any(
        path.startswith((".github/environments/", "packaging/android/", "release/", "deploy/"))
        or re.search(r"(?i)(signing|keystore|credential)", path)
        for path in paths
    ):
        return "privileged"
    if any(path.startswith(".github/") or path in {"CODEOWNERS", ".npmrc"} for path in paths):
        return "workflow"
    title = pr.get("title") or ""
    if re.search(r"(?i)\b(?:GHSA-[\w-]+|CVE-\d{4}-\d+|security (?:update|advisory))\b",
                 title + "\n" + (pr.get("body") or "")):
        return "security"
    if re.search(r"(?i)\bgroup(?:ed)?\b|\bwith (?:[2-9]|[1-9]\d+) updates\b", title):
        return "grouped"
    bump = BUMP.fullmatch(title)
    if not bump:
        return "unknown"
    name, old, new = bump.groups()
    if name.casefold() in TOOLCHAIN or any(
        path.endswith(("toolchain.toml", ".nvmrc", ".node-version", "pyproject.toml"))
        for path in paths
    ):
        return "toolchain"
    before, after = (tuple(map(int, v.split("."))) for v in (old, new))
    if after <= before:
        return "unknown"
    if before[0] != after[0]:
        return "major"
    if before[1] != after[1]:
        return "minor"
    if (not before[0] or name.casefold() not in pilot["patchPackages"] or len(files) != 1
            or files[0].get("status") != "modified" or "previous_filename" in files[0]):
        return "unknown"
    path = files[0].get("filename")
    if pilot["ecosystem"] == "cargo" and path == pilot["lockfile"]:
        return "patch"
    if pilot["ecosystem"] == "pip" and path in pilot["safeManifestPaths"]:
        edits = [line.casefold() for line in (files[0].get("patch") or "").splitlines()
                 if line.startswith(("+", "-"))]
        if edits == [f"-{name}=={old}".casefold(), f"+{name}=={new}".casefold()]:
            return "patch"
    return "unknown"


def pin_change(before, after, name, old, new):
    lines = before.splitlines(keepends=True)
    pins = [i for i, line in enumerate(lines)
            if line.rstrip("\r\n").casefold() == f"{name}=={old}".casefold()]
    if len(pins) != 1:
        return False
    i, = pins
    lines[i] = lines[i].replace("==" + old, "==" + new)
    return "".join(lines) == after


def cargo_graph(text, root):
    """Allow only an unambiguous v4 graph, with every registry node reachable."""
    doc = tomllib.loads(text)
    if set(doc) != {"version", "package"} or doc["version"] != 4:
        raise ValueError("unsupported lock format")
    graph = {}
    for item in doc["package"]:
        name = item["name"]
        if not re.fullmatch(r"[\w-]+", name, re.ASCII) or name in graph:
            raise ValueError("ambiguous node")
        if name != root and (item.get("source") != "registry+https://github.com/rust-lang/crates.io-index"
                             or not re.fullmatch("[0-9a-f]{64}", item.get("checksum", ""))):
            raise ValueError("unexpected registry or checksum")
        graph[name] = item
    seen, todo = set(), [root]
    while todo:
        key = todo.pop()
        if key not in seen:
            seen.add(key)
            todo.extend(graph[key].get("dependencies", []))
    if set(graph) != seen:
        raise ValueError("unreachable dependency")
    return graph


def cargo_change(before, after, name, old, new, pilot):
    left, right = (cargo_graph(text, pilot["rootPackage"]) for text in (before, after))
    if left.keys() != right.keys() or [k for k in left if left[k] != right[k]] != [name]:
        return False
    a, b = left[name], right[name]
    return (a["version"] == old and b["version"] == new and not a.get("dependencies")
            and a["checksum"] != b["checksum"]
            and b == {**a, "version": new, "checksum": b["checksum"]})


def tree(root, sha):
    if not SHA.fullmatch(sha):
        raise ValueError("missing revision")
    data = read(f"{root}/git/trees/{sha}")
    entries = {v["path"]: v for v in data["tree"]}
    if not entries or data.get("truncated") is not False or len(entries) != len(data["tree"]):
        raise ValueError("incomplete tree")
    return entries


def blob(root, entry):
    sha = entry["sha"]
    if entry["mode"] != "100644" or entry["type"] != "blob" or not SHA.fullmatch(sha):
        raise ValueError("unexpected file mode")
    obj = read(f"{root}/git/blobs/{sha}")
    if obj["encoding"] != "base64" or obj["sha"] != sha or not 0 < obj["size"] <= 512000:
        raise ValueError("invalid blob")
    raw = base64.b64decode(obj["content"].replace("\n", ""), validate=True)
    # Git object identity, not a cryptographic signature.
    oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    if len(raw) != obj["size"] or sha != oid:
        raise ValueError("inconsistent blob")
    return raw.decode("utf-8")


def dependency_proof(root, pr, files, pilot, base):
    head = pr["head"]["sha"]
    commit = read(f"{root}/commits/{head}")
    if (commit["sha"] != head or [p["sha"] for p in commit["parents"]] != [base]
            or not dependabot(commit["author"]) or commit["committer"]["login"] != "web-flow"
            or commit["commit"]["verification"]["verified"] is not True
            or commit["commit"]["message"].splitlines()[0] != pr["title"]):
        return None
    path = files[0]["filename"]
    a, b = tree(root, base), tree(root, head)
    if (a.keys() != b.keys() or [k for k in a if a[k]["sha"] != b[k]["sha"]
                                 or a[k]["mode"] != b[k]["mode"]] != [path]
            or b[path]["sha"] != files[0]["sha"]):
        return None
    workflows = tree(root, a[".github"]["sha"])["workflows"]
    if workflows["type"] != "tree" or workflows["sha"] != pilot["reviewedWorkflowTree"]:
        return None
    name, old, new = BUMP.fullmatch(pr["title"]).groups()
    name = name.casefold()
    before, after = blob(root, a[path]), blob(root, b[path])
    if pilot["ecosystem"] == "cargo":
        valid = (a["Cargo.toml"]["sha"] == pilot["reviewedCargoManifest"]
                 and cargo_change(before, after, name, old, new, pilot))
    else:
        valid = pin_change(before, after, name, old, new)
    if valid:
        return {"package": name, "from": old, "to": new, "base": base, "head": head,
                "path": path, "old_blob": a[path]["sha"], "new_blob": b[path]["sha"],
                "workflow_tree": workflows["sha"], "verified_bot_commit": True}
    return None
