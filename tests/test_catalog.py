"""Catalog schema, exact Decimal math, and security posture invariant tests."""

from __future__ import annotations

import copy
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from terrakit.catalog import (
    CatalogValidationError,
    load_catalog,
    resolve_default_catalog_path,
)
from terrakit.models import (
    AvailabilityTier,
    CloudProvider,
    ComponentCategory,
    SecurityPosture,
    WorkloadType,
)


def _read_raw_default_catalog() -> dict[str, Any]:
    path = resolve_default_catalog_path()
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def test_default_catalog_loads_complete_18_profile_matrix() -> None:
    catalog = load_catalog()
    assert catalog.catalog_version == "1.0.0"
    assert catalog.currency == "USD"
    assert len(catalog.profiles) == 18

    for cloud in CloudProvider:
        for posture in SecurityPosture:
            for availability in AvailabilityTier:
                profile = catalog.get_profile(
                    WorkloadType.THREE_TIER_WEB,
                    cloud,
                    posture,
                    availability,
                )
                assert isinstance(profile.total_monthly_cost_usd, Decimal)
                component_sum = sum(
                    (comp.monthly_cost_usd for comp in profile.components),
                    start=Decimal("0.00"),
                )
                assert component_sum == profile.total_monthly_cost_usd
                assert len(profile.components) == len(ComponentCategory)


def test_security_posture_and_secretless_invariants_across_all_profiles() -> None:
    catalog = load_catalog()
    for profile in catalog.profiles:
        controls = profile.security_controls
        assert controls.secretless_oidc is True
        assert controls.tls_enforced is True

        if profile.posture == SecurityPosture.ENTERPRISE_HARDENED:
            assert controls.enable_private_endpoints is True
            assert controls.enable_waf is True
            assert controls.enable_kms_cmk is True
        else:
            assert controls.enable_private_endpoints is False
            assert controls.enable_waf is False
            assert controls.enable_kms_cmk is False


def test_catalog_rejects_unquoted_json_floats(tmp_path: Path) -> None:
    bad_json = (
        '{"catalog_version": "1.0.0", "effective_date": "2026-01-01", '
        '"currency": "USD", "pricing_basis": "test", '
        '"profiles": [{"monthly_cost_usd": 42.50}]}'
    )
    bad_file = tmp_path / "float_catalog.json"
    bad_file.write_text(bad_json, encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="Unquoted floating-point literal"):
        load_catalog(bad_file)


def test_catalog_rejects_sub_cent_precision(tmp_path: Path) -> None:
    payload = _read_raw_default_catalog()
    payload["profiles"][0]["components"][1]["monthly_cost_usd"] = "18.005"
    payload["profiles"][0]["total_monthly_cost_usd"] = "42.505"

    bad_file = tmp_path / "subcent.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="sub-cent precision"):
        load_catalog(bad_file)


def test_catalog_rejects_mismatched_component_sum(tmp_path: Path) -> None:
    payload = _read_raw_default_catalog()
    payload["profiles"][0]["total_monthly_cost_usd"] = "999.99"

    bad_file = tmp_path / "bad_sum.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="component sum"):
        load_catalog(bad_file)


@pytest.mark.parametrize(
    "control_field",
    ["enable_private_endpoints", "enable_waf", "enable_kms_cmk"],
)
def test_catalog_rejects_enterprise_hardened_missing_mandatory_control(
    tmp_path: Path,
    control_field: str,
) -> None:
    payload = copy.deepcopy(_read_raw_default_catalog())
    hardened_entry = next(
        p for p in payload["profiles"] if p["posture"] == "enterprise_hardened"
    )
    hardened_entry["security_controls"][control_field] = False

    bad_file = tmp_path / f"missing_{control_field}.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="missing mandatory controls"):
        load_catalog(bad_file)


def test_catalog_rejects_disabled_secretless_oidc_even_in_public_rapid(tmp_path: Path) -> None:
    payload = _read_raw_default_catalog()
    payload["profiles"][0]["security_controls"]["secretless_oidc"] = False

    bad_file = tmp_path / "no_oidc.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="secretless_oidc=True"):
        load_catalog(bad_file)


def test_catalog_rejects_incomplete_v1_matrix_by_default(tmp_path: Path) -> None:
    payload = _read_raw_default_catalog()
    payload["profiles"] = payload["profiles"][:-1]

    partial_file = tmp_path / "partial.json"
    partial_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="missing required v1 matrix profiles"):
        load_catalog(partial_file)

    partial_catalog = load_catalog(partial_file, require_full_v1_matrix=False)
    assert len(partial_catalog.profiles) == 17


def test_catalog_rejects_non_monotonic_availability_pricing(tmp_path: Path) -> None:
    payload = _read_raw_default_catalog()
    # Make dev_lean cost more than balanced for azure/public_rapid
    dev_profile = payload["profiles"][0]
    dev_profile["components"][1]["monthly_cost_usd"] = "218.00"
    dev_profile["total_monthly_cost_usd"] = "242.50"

    bad_file = tmp_path / "non_monotonic.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(CatalogValidationError, match="Non-monotonic availability pricing"):
        load_catalog(bad_file)
