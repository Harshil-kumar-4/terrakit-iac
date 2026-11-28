"""Tests for DRY blueprint stacks, tfvars posture contracts, and terrakit validate CLI."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from typer.testing import CliRunner

from terrakit.cli import app
from terrakit.models import (
    AvailabilityTier,
    CloudProvider,
    FeasiblePlan,
    IntentRequest,
    SecurityPosture,
)
from terrakit.planner import solve_plan
from terrakit.renderer import TFVARS_FILENAME, write_plan_artifacts
from terrakit.validator import (
    CheckStatus,
    discover_all_stacks,
    validate_stack,
    validate_tfvars_contract,
)

runner = CliRunner()

ALL_6_STACK_PARAMS: list[tuple[CloudProvider, SecurityPosture, Decimal]] = [
    (CloudProvider.AZURE, SecurityPosture.PUBLIC_RAPID, Decimal("200")),
    (CloudProvider.AZURE, SecurityPosture.ENTERPRISE_HARDENED, Decimal("600")),
    (CloudProvider.AWS, SecurityPosture.PUBLIC_RAPID, Decimal("200")),
    (CloudProvider.AWS, SecurityPosture.ENTERPRISE_HARDENED, Decimal("600")),
    (CloudProvider.GCP, SecurityPosture.PUBLIC_RAPID, Decimal("200")),
    (CloudProvider.GCP, SecurityPosture.ENTERPRISE_HARDENED, Decimal("600")),
]


def test_discover_all_6_canonical_stacks_and_root_hcl() -> None:
    stacks = discover_all_stacks()
    assert len(stacks) == 6
    root_hcl = stacks[0].parents[2] / "root.hcl"
    assert root_hcl.is_file()
    for stack_dir in stacks:
        res = validate_stack(stack_dir, skip_iac_cli=True)
        assert res.passed is True
        assert res.checks[0].status == CheckStatus.PASSED


@pytest.mark.parametrize(("cloud", "posture", "budget"), ALL_6_STACK_PARAMS)
def test_generated_tfvars_passes_stack_contract_for_all_6_stacks(
    tmp_path: Path,
    cloud: CloudProvider,
    posture: SecurityPosture,
    budget: Decimal,
) -> None:
    plan = solve_plan(
        IntentRequest(
            cloud=cloud,
            posture=posture,
            availability=AvailabilityTier.BALANCED,
            budget_usd=budget,
        )
    )
    assert isinstance(plan, FeasiblePlan)
    tfvars_path, _ = write_plan_artifacts(plan, tmp_path)

    stack_dir = Path(plan.selected_profile.stack_path)
    check = validate_tfvars_contract(tfvars_path, stack_dir)
    assert check.status == CheckStatus.PASSED


def test_tfvars_contract_rejects_tampered_enterprise_hardened_posture(tmp_path: Path) -> None:
    plan = solve_plan(
        IntentRequest(
            cloud=CloudProvider.AZURE,
            posture=SecurityPosture.ENTERPRISE_HARDENED,
            availability=AvailabilityTier.PROD_HA,
            budget_usd=Decimal("600"),
        )
    )
    assert isinstance(plan, FeasiblePlan)
    tfvars_path, _ = write_plan_artifacts(plan, tmp_path)
    stack_dir = Path(plan.selected_profile.stack_path)

    tampered = json.loads(tfvars_path.read_text(encoding="utf-8"))
    tampered["enable_waf"] = False
    tfvars_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")

    check = validate_tfvars_contract(tfvars_path, stack_dir)
    assert check.status == CheckStatus.FAILED
    assert "Fail-closed gate" in check.detail


def test_tfvars_contract_rejects_cloud_or_posture_mismatch(tmp_path: Path) -> None:
    plan = solve_plan(
        IntentRequest(
            cloud=CloudProvider.AWS,
            posture=SecurityPosture.PUBLIC_RAPID,
            availability=AvailabilityTier.BALANCED,
            budget_usd=Decimal("200"),
        )
    )
    assert isinstance(plan, FeasiblePlan)
    tfvars_path, _ = write_plan_artifacts(plan, tmp_path)

    wrong_cloud_stack = Path("blueprints/three-tier-web/stacks/azure/public_rapid")
    cloud_check = validate_tfvars_contract(tfvars_path, wrong_cloud_stack)
    assert cloud_check.status == CheckStatus.FAILED
    assert "Cloud mismatch" in cloud_check.detail

    wrong_posture_stack = Path("blueprints/three-tier-web/stacks/aws/enterprise_hardened")
    posture_check = validate_tfvars_contract(tfvars_path, wrong_posture_stack)
    assert posture_check.status == CheckStatus.FAILED
    assert "Posture mismatch" in posture_check.detail


def test_cli_validate_command_with_stack_tfvars_and_json_output(tmp_path: Path) -> None:
    plan_res = runner.invoke(
        app,
        [
            "plan",
            "--cloud",
            "gcp",
            "--posture",
            "enterprise_hardened",
            "--availability",
            "balanced",
            "--budget",
            "400",
            "--out",
            str(tmp_path),
        ],
    )
    assert plan_res.exit_code == 0

    val_res = runner.invoke(
        app,
        [
            "validate",
            "--stack",
            "blueprints/three-tier-web/stacks/gcp/enterprise_hardened",
            "--tfvars",
            str(tmp_path / TFVARS_FILENAME),
            "--skip-iac-cli",
            "--json",
        ],
    )
    assert val_res.exit_code == 0
    payload = json.loads(val_res.stdout)
    assert len(payload) == 1
    assert payload[0]["passed"] is True
    assert len(payload[0]["checks"]) == 2
