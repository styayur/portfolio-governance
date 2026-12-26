#!/usr/bin/env python3
"""Mirror live public issues and PRs into the Styayur Portfolio project."""
from __future__ import annotations

import json, os, subprocess, sys, hashlib
import time

from pathlib import Path

from operations import POLICY
from audit_portfolio import OWNER, gh_json, is_error, public_repository

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = os.environ.get('PORTFOLIO_PROJECT_ID', 'PVT_kwHOE1hmpc4BoN2B')
OUT = Path(os.getenv("RUNNER_TEMP", ROOT / "evidence/baseline")) / "portfolio-project-sync.json"


def gql(query, variables):
    token = os.environ.get('PORTFOLIO_PROJECT_TOKEN')
    if not token:
        raise RuntimeError('PORTFOLIO_PROJECT_TOKEN is required for user-owned Projects V2')
    if query.lstrip().startswith("mutation") and not authorized():
        raise RuntimeError("Dry-run cannot mutate")
    env = os.environ.copy()
    env.pop("PORTFOLIO_PROJECT_TOKEN", None)
    env['GH_TOKEN'] = token
    p = subprocess.run(['gh', 'api', 'graphql', '--input', '-'], input=json.dumps({'query': query, 'variables': variables}), text=True, capture_output=True, env=env)
    if p.returncode:
        raise RuntimeError("Project API unavailable")
    data = json.loads(p.stdout)
    if data.get('errors'):
        raise RuntimeError("Project response incomplete")
    return data['data']


class SnapshotLag(RuntimeError):
    """A complete project view is not yet available."""


def project_snapshot():
    query = '''query($id:ID!, $cursor:String){ node(id:$id){ ... on ProjectV2 {
      id title fields(first:60){pageInfo{hasNextPage} nodes{ ... on ProjectV2FieldCommon{id name dataType}
        ... on ProjectV2SingleSelectField{id name options{id name}} }}
      items(first:100,after:$cursor){totalCount pageInfo{hasNextPage endCursor} nodes{id type content{ __typename
        ... on Issue{id number title state url repository{nameWithOwner isPrivate isArchived} labels(first:20){pageInfo{hasNextPage} nodes{name}} milestone{title}}
        ... on PullRequest{id number title state isDraft url repository{nameWithOwner isPrivate isArchived} labels(first:20){pageInfo{hasNextPage} nodes{name}} milestone{title}}
        ... on DraftIssue{id title}
      } fieldValues(first:30){pageInfo{hasNextPage} nodes{ ... on ProjectV2ItemFieldSingleSelectValue{name field{... on ProjectV2SingleSelectField{name}}}
        ... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{name}}}
        ... on ProjectV2ItemFieldDateValue{date field{... on ProjectV2FieldCommon{name}}} }} }}
    } } }'''
    total = None
    nodes, seen, cursor = [], set(), None
    while True:
        page = gql(query, {'id': PROJECT_ID, 'cursor': cursor})['node']
        if page['id'] != PROJECT_ID or page['fields']['pageInfo']['hasNextPage']:
            raise RuntimeError("Incomplete project fields")
        if total is None:
            total = page['items']['totalCount']
        if total != page['items']['totalCount']:
            raise SnapshotLag("Project changed during pagination")
        nodes.extend(page['items']['nodes'])
        info = page['items']['pageInfo']
        if not info['hasNextPage']:
            if len(nodes) < total and len({i['id'] for i in nodes}) == len(nodes):
                raise SnapshotLag('Incomplete or repeated project items')
            if len(nodes) != total or len({i['id'] for i in nodes}) != total:
                raise RuntimeError("Incomplete or repeated project items")
            page['items']['nodes'] = nodes
            return page
        cursor = info['endCursor']
        if not cursor or cursor in seen:
            raise RuntimeError('Invalid project cursor')
        seen.add(cursor)


def search_open():
    result = gh_json(['search/issues?q=owner%3Astyayur+is%3Aopen+is%3Apublic&per_page=100'],
                     paginate=True, collection='items')
    if is_error(result) or result.get('incomplete_results'):
        raise RuntimeError('Incomplete issue search')
    return result['items']


def update_field(item_id, field, option=None, text=None, day=None):
    inp = {'projectId': PROJECT_ID, 'itemId': item_id, 'fieldId': field['id']}
    if option:
        inp['value'] = {'singleSelectOptionId': option}
    elif day:
        inp['value'] = {'date': day}
    else:
        inp['value'] = {'text': text or ''}
    response = gql('''mutation($input:UpdateProjectV2ItemFieldValueInput!){updateProjectV2ItemFieldValue(input:$input){projectV2Item{id}}}''', {'input': inp})


    if response['updateProjectV2ItemFieldValue']['projectV2Item']['id'] != item_id:
        raise RuntimeError('Project write unconfirmed')


def label_names(content):
    return {node['name'] for node in ((content.get('labels') or {}).get('nodes') or [])}


def describe(content):
    labels = label_names(content)
    text = ((content.get('title') or '') + ' ' + ' '.join(labels)).casefold()
    if any(x in labels for x in ('type:security', 'type:bug', 'type:feature', 'type:maintenance')):
        work_type = next(x.split(':', 1)[1].title() for x in labels if x.startswith('type:'))
    elif 'security' in text or 'cve' in text or 'vulnerab' in text:
        work_type = 'Security'
    elif any(x in text for x in ('dependabot', 'bump', 'chore', 'deps', 'maintenance')):
        work_type = 'Maintenance'
    elif any(x in text for x in ('fix', 'bug', 'incorrect', 'failure', 'broken')):
        work_type = 'Bug'
    else:
        work_type = 'Feature'
    priority = next((x.split(':', 1)[1] for x in labels if x.startswith('priority:')), 'P2')
    if content.get('state') in ('CLOSED', 'MERGED'):
        status = 'Done'
    elif 'state:blocked' in labels or 'state:needs-evidence' in labels:
        status = 'Blocked'
    elif content.get('__typename') == 'PullRequest':
        status = 'Verification'
    else:
        status = 'Backlog'
    risk = 'R2' if content.get('__typename') == 'PullRequest' else None
    return {'status': status, 'type': work_type, 'priority': priority, 'risk': risk, 'evidence': content.get('url'), 'target': (content.get('milestone') or {}).get('title') or None}


# Only initialize empty Status. Other fields and existing human decisions are immutable.
MAX_ITEMS = POLICY["projects"]["items"]
MAX_FIELDS = POLICY["projects"]["fields"]


def authorized():
    return (os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("SYNC_APPLY") == "true"
            and PROJECT_ID == "PVT_kwHOE1hmpc4BoN2B")


def view(snapshot, public):
    fields = [f for f in snapshot["fields"]["nodes"] if f.get("name") == "Status"]
    if len(fields) != 1 or fields[0]["dataType"] != "SINGLE_SELECT":
        raise RuntimeError("Missing Status")
    field = fields[0]
    items = {}
    for item in snapshot["items"]["nodes"]:
        obj = item["content"]
        if not obj:
            raise RuntimeError("Project item not readable")
        if obj["__typename"] not in ("Issue", "PullRequest"):
            continue
        repo = obj["repository"]
        if repo["isPrivate"] or repo["isArchived"] or repo["nameWithOwner"].casefold() not in public:
            continue
        values = item["fieldValues"]
        if values["pageInfo"]["hasNextPage"] or obj["labels"]["pageInfo"]["hasNextPage"]:
            raise RuntimeError("Truncated fields or labels")
        current = [v["name"] for v in values["nodes"] if (v.get("field") or {}).get("name") == "Status"]
        if len(current) > 1 or obj["id"] in items:
            raise RuntimeError("Ambiguous content")
        items[obj["id"]] = (item["id"], current[0] if current else None, describe(obj)["status"])
    return field, items


def plan(public, issues):
    field, items = view(project_snapshot(), public)
    changes = {}
    for issue in issues:
        if issue["repository_url"].split("/repos/")[-1].casefold() not in public:
            continue
        key = issue["node_id"]
        if not key or key in changes:
            raise RuntimeError("Invalid search identity")
        if key not in items:
            # Add first. Initialize its empty Status in a subsequent reviewed plan.
            changes[key] = ("add", None, None)
    for key, (item, value, desired) in items.items():
        if value is None:
            if len([o for o in field["options"] if o["name"] == desired]) != 1:
                raise RuntimeError("Status option unavailable")
            changes[key] = ("initialize", item, desired)
    return field, changes, len(items) - sum(x[0] == "initialize" for x in changes.values())


def checkpoint(report):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    tmp.replace(OUT)


def confirm_write(public, key, item, desired):
    # Project connections may lag a successful mutation. Never replay the mutation.
    for delay in (0, 2, 5):
        if delay:
            time.sleep(delay)
        try:
            _, rows = view(project_snapshot(), public)
        except SnapshotLag:
            continue
        if key not in rows:
            continue
        current_item, value, _ = rows[key]
        if current_item != item:
            raise RuntimeError("Project identity changed")
        if desired is None or value == desired:
            return
        if value is not None:
            raise RuntimeError("Read-back conflict")
    raise RuntimeError("Read-back failed")


def execute(public, issues, apply=False):
    if apply and not authorized():
        raise RuntimeError("Identity outside write boundary")
    report = dict(mode="apply" if apply else "dry-run", status="BLOCKED", plan=[],
                  attempted=0, confirmed=0, read_back=0, blocked=0, missing_count=0)
    try:
        field, changes, untouched = plan(public, issues)
        # A manual preview covers one deterministic batch. The scheduled path
        # still rejects an oversized plan and cannot silently apply a subset.
        if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" and len(changes) > MAX_ITEMS:
            keys = sorted(changes)[:MAX_ITEMS]
            report["deferred"] = len(changes) - len(keys)
            changes = {key: changes[key] for key in keys}
        report.update(items=len(changes), fields=sum(v[0] == "initialize" for v in changes.values()),
                      untouched=untouched)
        for key, (op, _, desired) in changes.items():
            report["plan"].append(dict(ref=hashlib.sha256(key.encode()).hexdigest(), op=op,
                                       status="PLANNED", field="Status" if desired else None, desired=desired))
        if len(changes) > MAX_ITEMS or report["fields"] > MAX_FIELDS:
            report["blocked"] = len(changes)
            raise RuntimeError("Sync budget exceeded")
        report["digest"] = hashlib.sha256(json.dumps(sorted(report["plan"], key=lambda x: x["ref"]),
                                                     sort_keys=True).encode()).hexdigest()
        if apply and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
            if report["digest"] != os.getenv("APPROVED_PLAN"):
                raise RuntimeError("Reviewed plan changed")
        if apply:
            for rec, (key, (op, item, desired)) in zip(report["plan"], changes.items()):
                live, rows = view(project_snapshot(), public)
                if live != field:
                    raise RuntimeError("Schema drift")
                if op == "add":
                    if key in rows:
                        raise RuntimeError("Already present")
                    target = gql("""query($id:ID!){node(id:$id){... on Issue{id state repository{nameWithOwner isPrivate isArchived}}
                    ... on PullRequest{id state repository{nameWithOwner isPrivate isArchived}}}}""", {"id": key})["node"]
                    repo = target["repository"]
                    if (target["id"] != key or target["state"] != "OPEN" or repo["isPrivate"]
                            or repo["isArchived"] or repo["nameWithOwner"].casefold() not in public):
                        raise RuntimeError("Source changed")
                elif rows.get(key) != (item, None, desired):
                    raise RuntimeError("Target changed")
                rec["status"] = "ATTEMPTED"
                report["attempted"] += 1
                checkpoint(report)
                if op == "add":
                    result = gql("""mutation($input:AddProjectV2ItemByIdInput!){
                        addProjectV2ItemById(input:$input){item{id}}}""",
                        {"input": {"projectId": PROJECT_ID, "contentId": key}})
                    item = result["addProjectV2ItemById"]["item"]["id"]
                else:
                    option = next(o["id"] for o in field["options"] if o["name"] == desired)
                    update_field(item, field, option=option)
                report["confirmed"] += 1
                rec["status"] = "UNVERIFIED"
                confirm_write(public, key, item, desired)
                report["read_back"] += 1
                rec["status"] = "VERIFIED"
                checkpoint(report)
        report["status"] = "BATCH_COMPLETE" if report.get("deferred") else "PASS"
    finally:
        if report["status"] == "BLOCKED":
            report["blocked"] = max(1, len(report["plan"]) - report["read_back"])
            report["missing_count"] = report["blocked"]
        checkpoint(report)
    return report


def main():
    repos = gh_json([f"users/{OWNER}/repos?type=owner&per_page=100"], paginate=True)
    if not isinstance(repos, list) or not repos:
        raise RuntimeError("Repository enumeration unavailable")
    public = {r["full_name"].casefold() for r in repos if public_repository(r) and not r["archived"]}
    if not public:
        raise RuntimeError("No public targets")
    execute(public, search_open(), authorized())


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Project sync blocked. Inspect sanitized checkpoint if available.")
