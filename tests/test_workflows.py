import json
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r'^[0-9a-f]{40}$')


def workflow_files():
    return list((ROOT / '.github/workflows').glob('*.yml'))


def test_workflows_are_valid_yaml_and_pin_actions():
    for path in workflow_files():
        data = yaml.safe_load(path.read_text())
        assert isinstance(data, dict), path
        for line in path.read_text().splitlines():
            stripped = line.strip()
            if stripped.startswith('uses:'):
                ref = stripped.split('@', 1)[1].split()[0] if '@' in stripped else ''
                assert PIN.fullmatch(ref), f'{path}: action is not pinned: {stripped}'


def test_evidence_gate_is_not_an_executable_workflow():
    assert not (ROOT / '.github/workflows/reusable-portfolio-gate.yml').exists()
    retired = ROOT / 'evidence/retired/reusable-portfolio-gate.yml'
    assert retired.exists()
    live = '\n'.join(path.read_text(encoding='utf-8') for path in workflow_files())
    assert 'Portfolio Evidence Gate' not in live
    assert 'PORTFOLIO_AI_REVIEW' not in live
    assert 'reusable-portfolio-gate.yml' not in live


def test_caller_template_is_outside_executable_workflow_directory():
    assert not (ROOT / 'templates/caller-portfolio-gate.yml').exists()
    template = ROOT / 'evidence/retired/caller-portfolio-gate.yml'
    assert template.exists()
    assert 'PINNED_CENTRAL_SHA' in template.read_text()
    assert not (ROOT / '.github/workflows/portfolio-gate.yml').exists()


def test_historical_evidence_matrix_preserves_original_population():
    matrix = yaml.safe_load((ROOT / 'policy/evidence-matrix.v1.json').read_text())
    assert len(matrix['repositories']) == 30
    assert {'styayur/petite-grace', 'styayur/Skimmer-Scraper'} <= set(matrix['repositories'])
    assert 'styayur/site' not in matrix['repositories']

def test_manual_approval_is_not_wired_to_a_live_workflow():
    assert not (ROOT / '.github/workflows/portfolio-gate.yml').exists()
    assert not (ROOT / '.github/workflows/reusable-portfolio-gate.yml').exists()
    live = '\n'.join(path.read_text(encoding='utf-8') for path in workflow_files())
    assert 'manual_approval.py' not in live
    policy = json.loads((ROOT / 'policy/manual-approval.v1.json').read_text())
    assert policy['requiresStrictBaseFreshness'] is True
    assert policy['commands']['approve'] == '/portfolio approve-manual'


def test_dependency_observer_is_archived_and_never_had_write_access():
    assert not (ROOT / '.github/workflows/native-automerge.yml').exists()
    assert not any('dependency_governance.py' in p.read_text() for p in workflow_files())
    path = ROOT / 'evidence/retired/dependency-pilot.yml'
    text = path.read_text()
    data = yaml.safe_load(text)
    triggers = data.get('on', data.get(True, {}))
    assert 'pull_request_target' not in triggers
    assert set(triggers) == {'schedule', 'workflow_dispatch'}
    assert all(value == 'read' for value in data['permissions'].values())
    assert data['jobs']['observe']['if'] == "github.ref == 'refs/heads/main'"
    assert data['jobs']['observe']['steps'][0]['with']['persist-credentials'] is False


def test_agent_rendering_does_not_restore_retired_codeforge_checks(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import render_agents
    workflows = tmp_path / '.github' / 'workflows'
    workflows.mkdir(parents=True)
    (workflows / 'codeforge-regression.yml').write_text('name: CodeForge regression\n')
    (workflows / 'ci.yml').write_text('name: Native CI\n')
    rendered = render_agents.render({'name': 'sample'}, tmp_path)
    assert 'Native CI' in rendered
    assert 'codeforge-regression.yml' not in rendered
    assert 'CodeForge integration is retired' in rendered
    policy = json.loads((ROOT / 'policy/codeforge-retirement.json').read_text())
    assert policy['automaticChecks'] is False
    assert policy['requiredStatusChecks'] is False
    assert policy['releaseDependencies'] is False


def test_watchdog_is_read_only_and_never_samples_pr_heads():
    data = yaml.safe_load((ROOT / '.github/workflows/assurance-watchdog.yml').read_text())
    assert data['permissions'] == {'contents': 'read', 'actions': 'read'}
    assert data['jobs']['observe']['if'] == "github.ref == 'refs/heads/main'"
    code = (ROOT / 'scripts/sentinel.py').read_text()
    assert 'pulls?' not in code and 'evaluate(' not in code


def test_retired_tooling_cannot_install_a_gate():
    for path in ('.github/mcp.json', 'scripts/bootstrap_governance_prs.py', 'scripts/apply_rulesets.py'):
        assert not (ROOT / path).exists()


def test_agent_guide_omits_retired_callers(tmp_path):
    from scripts.render_agents import workflows
    directory = tmp_path / '.github/workflows'
    directory.mkdir(parents=True)
    for name in ('portfolio-gate', 'reusable-portfolio-gate', 'ci'):
        (directory / (name + '.yml')).write_text('name: ' + name)
    assert [row['name'] for row in workflows(tmp_path)] == ['ci']
