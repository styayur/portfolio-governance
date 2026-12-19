"""Verify the offline signature boundary using the Actions runner's Node runtime."""
from pathlib import Path
import subprocess


def test_governance_gate():
    subprocess.run(["node", str(Path(__file__).with_name("governance_gate.cjs"))], check=True)
