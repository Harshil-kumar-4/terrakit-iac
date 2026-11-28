"""Tests for byte-deterministic terraform.tfvars.json and DECISION_REPORT.md rendering."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from terrakit.catalog import load_catalog
from terrakit.models import (
    AvailabilityTier,
    CloudProvider,
    FeasiblePlan,
    IntentRequest,
    SecurityPosture,
    VetoResult,
)
from terrakit.planner import solve_plan
from terrakit.renderer import (
    DECISION_REPORT_FILENAME,
    TFVARS_FILENAME,
    render_decision_report_md,
    render_tfvars_json,
    write_plan_artifacts,
)


def _reject_float(token: str) -> Any:
    raise AssertionError(f"Unexpected float literal in terraform.tfvars.json: {token}")


def test_tfvars_json_is_float_free_secretless_and_byte_deterministic(tmp_path: Path) -> None:
    catalog = load_catalog()
    intent = IntentRequest(
        cloud=CloudProvider.AZURE,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=Decimal("550"),
        environment_name="prod",
    )
    plan = solve_plan(intent, catalog=catalog)
    assert isinstance(plan, FeasiblePlan)

    first_json = render_tfvars_json(plan)
    second_json = render_tfvars_json(plan)
    assert first_json == second_json

    parsed = json.loads(first_json, parse_float=_reject_float)
    assert parsed["cloud"] == "azure"
    assert parsed["security_posture"] == "enterprise_hardened"
    assert parsed["availability_tier"] == "prod_ha"
    assert parsed["environment_name"] == "prod"
    assert parsed["enable_private_endpoints"] is True
    assert parsed["enable_waf"] is True
    assert parsed["enable_kms_cmk"] is True
    assert parsed["secretless_oidc"] is True
    assert parsed["tls_enforced"] is True
    assert parsed["high_availability"] is True
    assert parsed["terrakit_metadata"]["estimated_monthly_cost_usd"] == "540.00"
    assert parsed["terrakit_metadata"]["remaining_budget_usd"] == "10.00"

    # Verify byte-identical LF disk output across two independent writes.
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"
    tfvars_a, report_a = write_plan_artifacts(plan, dir_a)
    tfvars_b, report_b = write_plan_artifacts(plan, dir_b)

    assert tfvars_a.name == TFVARS_FILENAME
    assert report_a.name == DECISION_REPORT_FILENAME
    assert tfvars_a.read_bytes() == tfvars_b.read_bytes()
    assert report_a.read_bytes() == report_b.read_bytes()
    assert b"\r\n" not in tfvars_a.read_bytes()
    assert b"\r\n" not in report_a.read_bytes()


def test_decision_report_md_contains_skus_costs_guardrails_and_rationale() -> None:
    catalog = load_catalog()
    intent = IntentRequest(
        cloud=CloudProvider.AWS,
        posture=SecurityPosture.PUBLIC_RAPID,
        availability=AvailabilityTier.BALANCED,
        budget_usd=Decimal("150"),
    )
    plan = solve_plan(intent, catalog=catalog)
    assert isinstance(plan, FeasiblePlan)

    report = render_decision_report_md(plan)
    assert "# Terrakit Architecture Decision Report" in report
    assert "`FEASIBLE`" in report
    assert "`$142.00/mo`" in report
    assert "`ECS_Fargate_2x_0v5_1GB`" in report
    assert "`RDS_Postgres_t4g_small`" in report
    assert "**Secretless OIDC / Managed Identity** | `ENABLED`" in report
    assert "**Private Endpoints / Isolated VPC** | `DISABLED`" in report


def test_decision_report_md_renders_veto_result_deterministically() -> None:
    catalog = load_catalog()
    intent = IntentRequest(
        cloud=CloudProvider.GCP,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=Decimal("150"),
    )
    veto = solve_plan(intent, catalog=catalog)
    assert isinstance(veto, VetoResult)

    md_first = render_decision_report_md(veto)
    md_second = render_decision_report_md(veto)
    assert md_first == md_second
    assert "# Terrakit Constraint Veto Report" in md_first
    assert "`CONSTRAINT_VETO`" in md_first
    assert "`$513.00`" in md_first
    assert "`private_endpoints`" in md_first


@pytest.mark.parametrize(
    "posture",
    [SecurityPosture.PUBLIC_RAPID, SecurityPosture.ENTERPRISE_HARDENED],
)
def test_tfvars_contains_no_plaintext_secret_keys(posture: SecurityPosture) -> None:
    catalog = load_catalog()
    plan = solve_plan(
        IntentRequest(
            cloud=CloudProvider.GCP,
            posture=posture,
            availability=AvailabilityTier.DEV_LEAN,
            budget_usd=Decimal("500"),
        ),
        catalog=catalog,
    )
    assert isinstance(plan, FeasiblePlan)
    rendered = render_tfvars_json(plan).lower()
    for forbidden in ("password", "api_key", "client_secret", "access_key", "private_key"):
        assert forbidden not in rendered
