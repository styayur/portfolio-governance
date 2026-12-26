"""Check special npm sources at the public inventory commit without running package code."""
import base64
import hashlib
import json
import re

from audit_portfolio import gh_json


def check(name, read):
    root = "apps/desktop/" if name == "AnamaAura" else ""
    manifest = json.loads(read(root + "package.json"))
    packages = json.loads(read(root + "package-lock.json"))["packages"]
    versions = {}
    if name == "Skimmer-Scraper":
        # Current builds resolve pinned tarballs through package imports.
        # Only read reviewed archive names at the sampled revision.
        imports = manifest.get("imports", {})
        if not imports:
            raise ValueError("Missing vendor import map")
        pins = json.loads(read("vendor/pins.json"))
        aliases = {key.split("/")[0] for key in imports}
        if (not {"jielliuq", "jielliuq-aperture", "jielliuq-continuity", "v2w-stream"} <= pins.keys()
                or aliases != {"#" + alias for alias in pins} or len(pins) > 16):
            raise ValueError("Unmatched vendor imports")
        for alias, item in pins.items():
            if not re.fullmatch(r"(?:jielliuq|v2w)[a-z0-9-]*", alias):
                raise ValueError("Invalid vendor alias")
            jielliuq = alias.startswith("jielliuq")
            package, repo, license_id = (("jielliuq", "Jielliuq", "AGPL-3.0-only") if jielliuq else
                                         ("v2w-stream", "V2Wpro", "MIT"))
            version = item["version"]
            path = item["archive"]
            if (not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?", version)
                    or path != f"vendor/{package}-{version}.tgz" or item["name"] != package
                    or item["repository"] != "github:styayur/" + repo or item["license"] != license_id
                    or "node_modules/" + alias in packages):
                raise ValueError("Vendor provenance drift")
            for key, paths in imports.items():
                if key.split("/")[0] == "#" + alias:
                    if not {"types", "import"} <= paths.keys() or not all(
                            re.fullmatch(r"\./vendor/" + alias + r"/runtime/(?:[\w-]+/)*[\w-]+(?:\.js|\.d\.ts)", value)
                            for value in paths.values()):
                        raise ValueError("Unexpected import path")
            digest = hashlib.sha512(read(path)).digest()
            if item["integrity"] != "sha512-" + base64.b64encode(digest).decode():
                raise ValueError("vendor digest")
            versions[alias] = version
    elif name == "rhizomaybor":
        local = json.loads(read("vendor/muya-core/package.json"))
        link = packages["node_modules/@muyajs/core"]
        if not (link["link"] and link["resolved"] == "vendor/muya-core"
                and local["name"] == "@muyajs/core"
                and local["version"] == packages["vendor/muya-core"]["version"]
                == manifest["dependencies"]["@muyajs/core"]):
            raise ValueError("workspace drift")
        versions[local["name"]] = local["version"]
    elif name == "AnamaAura":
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
