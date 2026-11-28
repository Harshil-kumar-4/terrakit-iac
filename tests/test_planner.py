"""Comprehensive deterministic planner tests across all 18 matrix profiles and vetoes."""

from __future__ import annotations

from decimal import Decimal
from itertools import product

import pytest
from pydantic import ValidationError

from terrakit.catalog import load_catalog
from terrakit.models import (
    AvailabilityTier,
    CloudCatalog,
    CloudProvider,
    FeasiblePlan,
    IntentRequest,
    PlanStatus,
    SecurityPosture,
    TradeOffKind,
    VetoResult,
    WorkloadType,
)
from terrakit.planner import EXIT_CODE_FEASIBLE, EXIT_CODE_VETO, solve_plan

ALL_18_MATRIX_KEYS: list[tuple[CloudProvider, SecurityPosture, AvailabilityTier]] = list(
    product(CloudProvider, SecurityPosture, AvailabilityTier)
)

ALL_9_HARDENED_KEYS: list[tuple[CloudProvider, AvailabilityTier]] = list(
    product(CloudProvider, AvailabilityTier)
)


@pytest.fixture(scope="module")
def catalog() -> CloudCatalog:
    return load_catalog()


@pytest.mark.parametrize(("cloud", "posture", "availability"), ALL_18_MATRIX_KEYS)
def test_all_18_profiles_succeed_at_exact_cent_budget_ceiling(
    catalog: CloudCatalog,
    cloud: CloudProvider,
    posture: SecurityPosture,
    availability: AvailabilityTier,
) -> None:
    expected = catalog.get_profile(WorkloadType.THREE_TIER_WEB, cloud, posture, availability)
    intent = IntentRequest(
        cloud=cloud,
        posture=posture,
        availability=availability,
        budget_usd=expected.total_monthly_cost_usd,
    )

    outcome = solve_plan(intent, catalog=catalog)
    assert isinstance(outcome, FeasiblePlan)
    assert outcome.status == PlanStatus.FEASIBLE
    assert outcome.exit_code == EXIT_CODE_FEASIBLE
    assert outcome.selected_profile.profile_id == expected.profile_id
    assert outcome.estimated_monthly_cost_usd == expected.total_monthly_cost_usd
    assert outcome.remaining_budget_usd == Decimal("0.00")
    assert outcome.budget_utilization_pct == Decimal("100.00")


@pytest.mark.parametrize(("cloud", "posture", "availability"), ALL_18_MATRIX_KEYS)
def test_all_18_profiles_succeed_with_headroom_and_exact_decimal_math(
    catalog: CloudCatalog,
    cloud: CloudProvider,
    posture: SecurityPosture,
    availability: AvailabilityTier,
) -> None:
    expected = catalog.get_profile(WorkloadType.THREE_TIER_WEB, cloud, posture, availability)
    headroom = Decimal("75.25")
    intent = IntentRequest(
        cloud=cloud,
        posture=posture,
        availability=availability,
        budget_usd=expected.total_monthly_cost_usd + headroom,
    )

    outcome = solve_plan(intent, catalog=catalog)
    assert isinstance(outcome, FeasiblePlan)
    assert outcome.remaining_budget_usd == headroom
    assert outcome.estimated_monthly_cost_usd + outcome.remaining_budget_usd == intent.budget_usd


@pytest.mark.parametrize(("cloud", "posture", "availability"), ALL_18_MATRIX_KEYS)
def test_all_18_profiles_veto_when_one_cent_below_minimum_cost(
    catalog: CloudCatalog,
    cloud: CloudProvider,
    posture: SecurityPosture,
    availability: AvailabilityTier,
) -> None:
    expected = catalog.get_profile(WorkloadType.THREE_TIER_WEB, cloud, posture, availability)
    intent = IntentRequest(
        cloud=cloud,
        posture=posture,
        availability=availability,
        budget_usd=expected.total_monthly_cost_usd - Decimal("0.01"),
    )

    outcome = solve_plan(intent, catalog=catalog)
    assert isinstance(outcome, VetoResult)
    assert outcome.status == PlanStatus.CONSTRAINT_VETO
    assert outcome.exit_code == EXIT_CODE_VETO
    assert outcome.minimum_required_budget_usd == expected.total_monthly_cost_usd
    assert outcome.budget_shortfall_usd == Decimal("0.01")
    assert 2 <= len(outcome.trade_offs) <= 3
    assert outcome.trade_offs[0].kind == TradeOffKind.RAISE_BUDGET
    assert outcome.trade_offs[0].estimated_monthly_cost_usd == expected.total_monthly_cost_usd


@pytest.mark.parametrize(("cloud", "availability"), ALL_9_HARDENED_KEYS)
@pytest.mark.parametrize("low_budget", [Decimal("50.00"), Decimal("100.00"), Decimal("150.00")])
def test_enterprise_hardened_low_budget_always_vetoes_and_never_downgrades(
    catalog: CloudCatalog,
    cloud: CloudProvider,
    availability: AvailabilityTier,
    low_budget: Decimal,
) -> None:
    intent = IntentRequest(
        cloud=cloud,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=availability,
        budget_usd=low_budget,
    )

    outcome = solve_plan(intent, catalog=catalog)
    assert isinstance(outcome, VetoResult)
    assert outcome.exit_code == 2
    assert outcome.enforced_guardrails == (
        "private_endpoints",
        "waf",
        "kms_cmk",
        "secretless_oidc",
        "tls_enforced",
    )
    assert "refuses to silently drop" in outcome.veto_reason

    for option in outcome.trade_offs:
        if option.preserves_security_posture:
            assert option.posture == SecurityPosture.ENTERPRISE_HARDENED
            assert option.dropped_security_controls == ()
        else:
            assert option.kind == TradeOffKind.RELAX_POSTURE_EXPLICIT
            assert option.posture == SecurityPosture.PUBLIC_RAPID
            assert set(option.dropped_security_controls) == {
                "private_endpoints",
                "waf",
                "kms_cmk",
            }


def test_sprint_gate_azure_enterprise_hardened_150_veto_vs_550_feasible(
    catalog: CloudCatalog,
) -> None:
    veto_intent = IntentRequest(
        cloud=CloudProvider.AZURE,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=Decimal("150"),
    )
    veto = solve_plan(veto_intent, catalog=catalog)
    assert isinstance(veto, VetoResult)
    assert veto.exit_code == 2
    assert veto.minimum_required_budget_usd == Decimal("540.00")
    assert veto.minimum_posture_budget_usd == Decimal("276.00")
    assert veto.budget_shortfall_usd == Decimal("390.00")

    feasible_intent = IntentRequest(
        cloud=CloudProvider.AZURE,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=Decimal("550"),
    )
    feasible = solve_plan(feasible_intent, catalog=catalog)
    assert isinstance(feasible, FeasiblePlan)
    assert feasible.exit_code == 0
    assert feasible.estimated_monthly_cost_usd == Decimal("540.00")
    assert feasible.remaining_budget_usd == Decimal("10.00")


def test_veto_offers_peer_cloud_when_peer_preserves_posture_and_fits_budget(
    catalog: CloudCatalog,
) -> None:
    # Azure enterprise_hardened/prod_ha is $540; GCP enterprise_hardened/prod_ha is $513.
    # At $520/mo, GCP fits without dropping enterprise_hardened or prod_ha!
    intent = IntentRequest(
        cloud=CloudProvider.AZURE,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=Decimal("520.00"),
    )
    outcome = solve_plan(intent, catalog=catalog)
    assert isinstance(outcome, VetoResult)

    switch_options = [opt for opt in outcome.trade_offs if opt.kind == TradeOffKind.SWITCH_CLOUD]
    assert len(switch_options) == 1
    peer = switch_options[0]
    assert peer.cloud == CloudProvider.GCP
    assert peer.posture == SecurityPosture.ENTERPRISE_HARDENED
    assert peer.availability == AvailabilityTier.PROD_HA
    assert peer.fits_current_budget is True
    assert peer.preserves_security_posture is True


def test_intent_rejects_floats_and_non_positive_budgets() -> None:
    with pytest.raises(ValidationError, match="Float and boolean values are forbidden"):
        IntentRequest(
            cloud=CloudProvider.AWS,
            posture=SecurityPosture.PUBLIC_RAPID,
            budget_usd=150.0,
        )

    with pytest.raises(ValidationError, match=r"strictly greater than 0\.00"):
        IntentRequest(
            cloud=CloudProvider.AWS,
            posture=SecurityPosture.PUBLIC_RAPID,
            budget_usd=0,
        )

    with pytest.raises(ValidationError, match=r"strictly greater than 0\.00"):
        IntentRequest(
            cloud=CloudProvider.AWS,
            posture=SecurityPosture.PUBLIC_RAPID,
            budget_usd=Decimal("-10.00"),
        )


def test_byte_deterministic_serialization_across_repeated_invocations(
    catalog: CloudCatalog,
) -> None:
    feasible_intent = IntentRequest(
        cloud=CloudProvider.GCP,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.BALANCED,
        budget_usd="350.00",
        region_override="europe-west1",
    )
    first_feasible = solve_plan(feasible_intent, catalog=catalog).model_dump_json(indent=2)
    second_feasible = solve_plan(feasible_intent, catalog=catalog).model_dump_json(indent=2)
    assert first_feasible == second_feasible
    assert '"effective_region": "europe-west1"' in first_feasible

    veto_intent = IntentRequest(
        cloud=CloudProvider.AWS,
        posture=SecurityPosture.ENTERPRISE_HARDENED,
        availability=AvailabilityTier.PROD_HA,
        budget_usd=200,
    )
    first_veto = solve_plan(veto_intent, catalog=catalog).model_dump_json(indent=2)
    second_veto = solve_plan(veto_intent, catalog=catalog).model_dump_json(indent=2)
    assert first_veto == second_veto
