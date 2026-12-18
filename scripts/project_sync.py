#!/usr/bin/env python3
"""Mirror live public issues and PRs into the Styayur Portfolio project."""
from __future__ import annotations

import json, os, subprocess, time
from datetime import date
from pathlib import Path

from audit_portfolio import OWNER, gh_json, is_error, public_repository

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = os.environ.get('PORTFOLIO_PROJECT_ID', 'PVT_kwHOE1hmpc4BoN2B')
OUT = Path(os.getenv("RUNNER_TEMP", ROOT / "evidence/baseline")) / "portfolio-project-sync.json"


def gql(query, variables):
    token = os.environ.get('PORTFOLIO_PROJECT_TOKEN')
    if not token:
        raise RuntimeError('PORTFOLIO_PROJECT_TOKEN is required for user-owned Projects V2')
    env = os.environ.copy()
    env['GH_TOKEN'] = token
    p = subprocess.run(['gh', 'api', 'graphql', '--input', '-'], input=json.dumps({'query': query, 'variables': variables}), text=True, capture_output=True, env=env)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip())
    data = json.loads(p.stdout)
    if data.get('errors'):
        raise RuntimeError(json.dumps(data['errors'], ensure_ascii=False))
    return data['data']


def project_snapshot():
    query = '''query($id:ID!, $cursor:String){ node(id:$id){ ... on ProjectV2 {
      id title fields(first:60){nodes{ ... on ProjectV2FieldCommon{id name dataType}
        ... on ProjectV2SingleSelectField{id name options{id name}} }}
      items(first:100,after:$cursor){pageInfo{hasNextPage endCursor} nodes{id type content{ __typename
        ... on Issue{id number title state url repository{nameWithOwner} labels(first:20){nodes{name}} milestone{title}}
        ... on PullRequest{id number title state isDraft url repository{nameWithOwner} labels(first:20){nodes{name}} milestone{title}}
        ... on DraftIssue{id title}
      } fieldValues(first:30){nodes{ ... on ProjectV2ItemFieldSingleSelectValue{name field{... on ProjectV2SingleSelectField{name}}}
        ... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{name}}}
        ... on ProjectV2ItemFieldDateValue{date field{... on ProjectV2FieldCommon{name}}} }} }}
    } } }'''
    nodes, seen, cursor = [], set(), None
    while True:
        page = gql(query, {'id': PROJECT_ID, 'cursor': cursor})['node']
        nodes.extend(page['items']['nodes'])
        info = page['items']['pageInfo']
        if not info['hasNextPage']:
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


def pick_option(fields, field_name, value):
    for field in fields.values():
        if field['name'] == field_name:
            for option in field.get('options', []):
                if option['name'] == value:
                    return option['id']
    return None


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


def main():
    snapshot = project_snapshot()
    fields = {f['name']: f for f in snapshot['fields']['nodes']}
    existing = {}
    for item in snapshot['items']['nodes']:
        content = item.get('content') or {}
        if content.get('url'):
            existing[content['url']] = item
    repositories = gh_json([f'users/{OWNER}/repos?type=owner&per_page=100'], paginate=True)
    if is_error(repositories) or not isinstance(repositories, list):
        raise RuntimeError('Cannot read live public repositories for Project sync')
    public = {
        repo['full_name'].casefold()
        for repo in repositories
        if public_repository(repo) and repo.get('archived') is False
    }
    added = []
    expected = set()
    for issue in search_open():
        url = issue.get('html_url')
        if not url:
            continue
        repo = issue.get('repository_url', '').split('/repos/')[-1]
        if repo.casefold() not in public:
            continue
        expected.add(url)
        if url in existing:
            continue
        node_id = issue.get('node_id')
        if not node_id:
            continue
        result = gql('''mutation($input:AddProjectV2ItemByIdInput!){addProjectV2ItemById(input:$input){item{id}}}''', {'input': {'projectId': PROJECT_ID, 'contentId': node_id}})
        added.append({'url': url, 'itemId': result['addProjectV2ItemById']['item']['id']})
    snapshot = project_snapshot()
    fields = {f['name']: f for f in snapshot['fields']['nodes']}
    status_option = {o['name']: o['id'] for o in fields['Status'].get('options', [])}
    verified = date.today().isoformat()
    records = []
    for item in snapshot['items']['nodes']:
        content = item.get('content') or {}
        if content.get('__typename') not in {'Issue', 'PullRequest'} or not content.get('url'):
            continue
        if (content.get('repository') or {}).get('nameWithOwner', '').casefold() not in public:
            continue
        values = describe(content)
        record = {'subject': content['url'], 'itemId': item['id'], 'repository': (content.get('repository') or {}).get('nameWithOwner'), 'status': 'PASS'}
        try:
            if values['status'] not in status_option:
                raise RuntimeError('Missing project status option')
            update_field(item['id'], fields['Status'], option=status_option[values['status']])
            if 'Work Type' in fields:
                option = pick_option(fields, 'Work Type', values['type'])
                if option: update_field(item['id'], fields['Work Type'], option=option)
            if 'Priority' in fields:
                option = pick_option(fields, 'Priority', values['priority'])
                if option: update_field(item['id'], fields['Priority'], option=option)
            if values['risk'] and 'Risk' in fields:
                option = pick_option(fields, 'Risk', values['risk'])
                if option: update_field(item['id'], fields['Risk'], option=option)
            if 'Evidence' in fields:
                update_field(item['id'], fields['Evidence'], text=values['evidence'] or '')
            if values['target'] and 'Target Release' in fields:
                update_field(item['id'], fields['Target Release'], text=values['target'])
            if 'Last Verified' in fields:
                update_field(item['id'], fields['Last Verified'], day=verified)
        except Exception as exc:
            record['status'] = 'BLOCKED'
            record['reason'] = type(exc).__name__
        records.append(record)
    missing = expected - {r['subject'] for r in records}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'projectId': PROJECT_ID, 'projectTitle': snapshot.get('title'), 'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'added': added, 'records': records, 'missing_count': len(missing)}, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'project': snapshot.get('title'), 'added': len(added), 'synced': len(records), 'blocked': sum(r['status']=='BLOCKED' for r in records)}, ensure_ascii=False))

    if missing or any(r['status'] != 'PASS' for r in records):
        raise RuntimeError('Incomplete project sync')


if __name__ == '__main__':
    main()
