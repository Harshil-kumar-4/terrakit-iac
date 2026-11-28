"""Loader and strict validator for versioned Terrakit cloud hosting catalogs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

from pydantic import ValidationError

from terrakit.models import (
    AvailabilityTier,
    CloudCatalog,
    CloudProvider,
    SecurityPosture,
    WorkloadType,
)

DEFAULT_CATALOG_FILENAME: Final[str] = "hosting_profiles_v1.json"


class CatalogValidationError(ValueError):
    """Raised when a cloud hosting catalog is missing, malformed, or violates invariants."""


def _reject_json_float(raw_token: str) -> Any:
    """Reject unquoted JSON floating-point numbers to guarantee exact Decimal strings."""
    raise CatalogValidationError(
        f"Unquoted floating-point literal {raw_token!r} is forbidden in catalog JSON; "
        "encode all USD monetary amounts as exact decimal strings (e.g. \"42.50\")."
    )


def resolve_default_catalog_path() -> Path:
    """Locate hosting_profiles_v1.json from the repository checkout or wheel bundle."""
    package_dir = Path(__file__).resolve().parent
    repo_candidate = package_dir.parents[1] / "catalog" / DEFAULT_CATALOG_FILENAME
    if repo_candidate.is_file():
        return repo_candidate

    bundled_candidate = package_dir / "_bundled_catalog" / DEFAULT_CATALOG_FILENAME
    if bundled_candidate.is_file():
        return bundled_candidate

    raise CatalogValidationError(
        f"Default catalog {DEFAULT_CATALOG_FILENAME!r} not found at "
        f"{repo_candidate} or {bundled_candidate}."
    )


def _assert_full_v1_matrix(catalog: CloudCatalog) -> None:
    """Verify that all 18 v1 (3 clouds x 2 postures x 3 availability) profiles exist."""
    missing: list[str] = []
    for cloud in CloudProvider:
        for posture in SecurityPosture:
            for availability in AvailabilityTier:
                try:
                    catalog.get_profile(
                        WorkloadType.THREE_TIER_WEB,
                        cloud,
                        posture,
                        availability,
                    )
                except KeyError:
                    missing.append(
                        f"{cloud.value}/{WorkloadType.THREE_TIER_WEB.value}/"
                        f"{posture.value}/{availability.value}"
                    )
    if missing:
        joined = ", ".join(missing)
        raise CatalogValidationError(
            f"Catalog v{catalog.catalog_version} is missing required v1 matrix profiles: {joined}"
        )


def load_catalog(
    path: Path | str | None = None,
    *,
    require_full_v1_matrix: bool = True,
) -> CloudCatalog:
    """Load and strictly validate a versioned Terrakit cloud hosting catalog."""
    catalog_path = Path(path) if path is not None else resolve_default_catalog_path()
    try:
        raw_text = catalog_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CatalogValidationError(
            f"Unable to read catalog file at {catalog_path}: {exc}"
        ) from exc

    try:
        payload = json.loads(raw_text, parse_float=_reject_json_float)
    except CatalogValidationError:
        raise
    except json.JSONDecodeError as exc:
        raise CatalogValidationError(
            f"Malformed JSON in catalog {catalog_path}: {exc}"
        ) from exc

    try:
        catalog = CloudCatalog.model_validate(payload)
    except ValidationError as exc:
        raise CatalogValidationError(
            f"Catalog schema or invariant validation failed for {catalog_path}:\n{exc}"
        ) from exc

    if require_full_v1_matrix:
        _assert_full_v1_matrix(catalog)

    return catalog
