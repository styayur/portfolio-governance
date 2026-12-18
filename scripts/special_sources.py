"""Check special npm sources at the public inventory commit without running package code."""
import base64
import hashlib
import json
import re

from audit_portfolio import gh_json


def check(name, read):
    root = "apps/desktop/" if name == "local-context-engine" else ""
    manifest = json.loads(read(root + "package.json"))
    packages = json.loads(read(root + "package-lock.json"))["packages"]
    versions = {}
    if name == "Skimmer-Scraper":
        for alias in ("jielliuq", "jielliuq-aperture", "jielliuq-continuity", "v2w-stream"):
            path = manifest["dependencies"][alias]
            item = packages["node_modules/" + alias]
            if path != item["resolved"] or not re.fullmatch(r"file:vendor/[\w.-]+\.tgz", path):
                raise ValueError("vendor path")
            digest = hashlib.sha512(read(path[5:])).digest()
            if item["integrity"] != "sha512-" + base64.b64encode(digest).decode():
                raise ValueError("vendor digest")
            versions[alias] = item["version"]
    elif name == "rhizomaybor":
        local = json.loads(read("vendor/muya-core/package.json"))
        link = packages["node_modules/@muyajs/core"]
        if not (link["link"] and link["resolved"] == "vendor/muya-core"
                and local["name"] == "@muyajs/core"
                and local["version"] == packages["vendor/muya-core"]["version"]
                == manifest["dependencies"]["@muyajs/core"]):
            raise ValueError("workspace drift")
        versions[local["name"]] = local["version"]
    elif name == "local-context-engine":
        for key, spec in {
            "@typescript/native": manifest["devDependencies"]["@typescript/native"],
            "@typescript/old": packages["node_modules/typescript"]["dependencies"]["@typescript/old"],
        }.items():
            entry = packages["node_modules/" + key]
            if not spec.startswith("npm:typescript@") or entry["name"] != "typescript":
                raise ValueError("typescript alias drift")
            versions[key] = entry["version"]
    else:
        raise ValueError("unknown source")
    return versions


def observe(repo):
    def read(path):
        data = gh_json([f"repos/{repo['full_name']}/contents/{path}?ref={repo['default_branch_sha']}"])
        if data.get("encoding") != "base64":
            raise ValueError("content unavailable")
        return base64.b64decode(data["content"])

    try:
        return {"status": "verified", "versions": check(repo["name"], read)}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"status": "unverified"}
