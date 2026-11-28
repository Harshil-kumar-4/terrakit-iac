"""Strict domain models and invariants for the Terrakit deterministic planner."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from enum import StrEnum
from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

CENT = Decimal("0.01")


class WorkloadType(StrEnum):
    """Supported v1 workload archetypes."""

    THREE_TIER_WEB = "three-tier-web"


class CloudProvider(StrEnum):
    """Supported target cloud providers."""

    AZURE = "azure"
    AWS = "aws"
    GCP = "gcp"


class SecurityPosture(StrEnum):
    """Security and network isolation contract."""

    PUBLIC_RAPID = "public_rapid"
    ENTERPRISE_HARDENED = "enterprise_hardened"


class AvailabilityTier(StrEnum):
    """Redundancy and uptime tier in ascending resilience order."""

    DEV_LEAN = "dev_lean"
    BALANCED = "balanced"
    PROD_HA = "prod_ha"


AVAILABILITY_ORDER: tuple[AvailabilityTier, ...] = (
    AvailabilityTier.DEV_LEAN,
    AvailabilityTier.BALANCED,
    AvailabilityTier.PROD_HA,
)


class ComponentCategory(StrEnum):
    """Canonical architecture layers required in every hosting profile."""

    NETWORKING = "networking"
    COMPUTE = "compute"
    DATABASE = "database"
    FRONTEND = "frontend"
    SECRETS_OIDC = "secrets_oidc"
    WAF_OBSERVABILITY = "waf_observability"


COMPONENT_CATEGORY_ORDER: tuple[ComponentCategory, ...] = (
    ComponentCategory.NETWORKING,
    ComponentCategory.COMPUTE,
    ComponentCategory.DATABASE,
    ComponentCategory.FRONTEND,
    ComponentCategory.SECRETS_OIDC,
    ComponentCategory.WAF_OBSERVABILITY,
)


class PlanStatus(StrEnum):
    """Outcome discriminator for Terrakit constraint solving."""

    FEASIBLE = "FEASIBLE"
    CONSTRAINT_VETO = "CONSTRAINT_VETO"


class TradeOffKind(StrEnum):
    """Actionable remediation categories emitted on a Constraint Veto."""

    RAISE_BUDGET = "raise_budget"
    LOWER_AVAILABILITY = "lower_availability"
    SWITCH_CLOUD = "switch_cloud"
    RELAX_POSTURE_EXPLICIT = "relax_posture_explicit"


def parse_strict_decimal_usd(value: object) -> Decimal:
    """Convert exact string, int, or Decimal to a 2-decimal USD Decimal; reject floats."""
    if isinstance(value, (bool, float)):
        raise ValueError(
            "Float and boolean values are forbidden for USD fields; "
            "use Decimal, int, or an exact decimal string."
        )
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError("Monetary string cannot be empty.")
        try:
            dec = Decimal(stripped)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid monetary decimal string: {value!r}") from exc
    else:
        raise ValueError(f"Unsupported type for USD monetary field: {type(value).__name__}")

    if not dec.is_finite():
        raise ValueError("Monetary value must be finite.")

    quantized = dec.quantize(CENT)
    if dec != quantized:
        raise ValueError(
            f"Monetary value {value!r} has sub-cent precision; exact cent values are required."
        )
    return quantized


StrictUSD = Annotated[Decimal, BeforeValidator(parse_strict_decimal_usd)]


class SecurityControls(BaseModel):
    """Mandatory and posture-specific security control flags."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enable_private_endpoints: bool
    enable_waf: bool
    enable_kms_cmk: bool
    secretless_oidc: bool
    tls_enforced: bool

    def enabled_guardrails(self) -> tuple[str, ...]:
        """Return active guardrail identifiers in canonical order."""
        items: list[str] = []
        if self.enable_private_endpoints:
            items.append("private_endpoints")
        if self.enable_waf:
            items.append("waf")
        if self.enable_kms_cmk:
            items.append("kms_cmk")
        if self.secretless_oidc:
            items.append("secretless_oidc")
        if self.tls_enforced:
            items.append("tls_enforced")
        return tuple(items)


class ComponentSpec(BaseModel):
    """Single billable architecture component in a cloud hosting profile."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    category: ComponentCategory
    service: str = Field(min_length=1)
    sku: str = Field(min_length=1)
    monthly_cost_usd: StrictUSD
    description: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_non_negative_cost(self) -> ComponentSpec:
        if self.monthly_cost_usd < Decimal("0.00"):
            raise ValueError("Component monthly_cost_usd cannot be negative.")
        return self


class HostingProfile(BaseModel):
    """Complete SKU, security guardrail, and Decimal pricing contract for one topology."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = Field(min_length=1)
    workload: WorkloadType
    cloud: CloudProvider
    posture: SecurityPosture
    availability: AvailabilityTier
    default_region: str = Field(min_length=1)
    stack_path: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    high_availability: bool
    min_replicas: int = Field(ge=0)
    max_replicas: int = Field(ge=1)
    backup_retention_days: int = Field(ge=1)
    security_controls: SecurityControls
    components: tuple[ComponentSpec, ...]
    total_monthly_cost_usd: StrictUSD
    rationale: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_invariants(self) -> HostingProfile:
        expected_id = (
            f"{self.cloud.value}-{self.workload.value}-"
            f"{self.posture.value}-{self.availability.value}"
        )
        if self.profile_id != expected_id:
            raise ValueError(
                f"profile_id {self.profile_id!r} must match canonical key {expected_id!r}."
            )

        if self.min_replicas > self.max_replicas:
            raise ValueError("min_replicas cannot exceed max_replicas.")

        expected_ha = self.availability == AvailabilityTier.PROD_HA
        if self.high_availability is not expected_ha:
            raise ValueError(
                f"high_availability must be {expected_ha} "
                f"for availability={self.availability.value}."
            )

        # Hard Invariant: Secretless OIDC + TLS enforced across ALL profiles.
        if not self.security_controls.secretless_oidc:
            raise ValueError(f"Profile {self.profile_id} violates secretless_oidc=True invariant.")
        if not self.security_controls.tls_enforced:
            raise ValueError(f"Profile {self.profile_id} violates tls_enforced=True invariant.")

        # Hard Invariant: Fail-closed enterprise_hardened controls.
        if self.posture == SecurityPosture.ENTERPRISE_HARDENED:
            missing: list[str] = []
            if not self.security_controls.enable_private_endpoints:
                missing.append("enable_private_endpoints")
            if not self.security_controls.enable_waf:
                missing.append("enable_waf")
            if not self.security_controls.enable_kms_cmk:
                missing.append("enable_kms_cmk")
            if missing:
                joined = ", ".join(missing)
                raise ValueError(
                    f"enterprise_hardened profile {self.profile_id} missing mandatory controls: "
                    f"{joined}."
                )

        categories = tuple(component.category for component in self.components)
        if categories != COMPONENT_CATEGORY_ORDER:
            expected_cats = [c.value for c in COMPONENT_CATEGORY_ORDER]
            actual_cats = [c.value for c in categories]
            raise ValueError(
                f"Profile {self.profile_id} components must appear in canonical order "
                f"{expected_cats}, got {actual_cats}."
            )

        computed_sum = sum(
            (component.monthly_cost_usd for component in self.components),
            start=Decimal("0.00"),
        ).quantize(CENT)
        if computed_sum != self.total_monthly_cost_usd:
            raise ValueError(
                f"Profile {self.profile_id} declared total_monthly_cost_usd "
                f"{self.total_monthly_cost_usd} != component sum {computed_sum}."
            )

        return self


class CloudCatalog(BaseModel):
    """Versioned multi-cloud catalog validated for uniqueness and cost monotonicity."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    catalog_version: str = Field(min_length=1)
    effective_date: str = Field(min_length=1)
    currency: Literal["USD"] = "USD"
    pricing_basis: str = Field(min_length=1)
    profiles: tuple[HostingProfile, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_catalog_consistency(self) -> CloudCatalog:
        seen_ids: set[str] = set()
        index: dict[
            tuple[WorkloadType, CloudProvider, SecurityPosture, AvailabilityTier], HostingProfile
        ] = {}

        for profile in self.profiles:
            if profile.profile_id in seen_ids:
                raise ValueError(f"Duplicate profile_id in catalog: {profile.profile_id}")
            seen_ids.add(profile.profile_id)
            key = (profile.workload, profile.cloud, profile.posture, profile.availability)
            if key in index:
                raise ValueError(f"Duplicate topology key in catalog: {key}")
            index[key] = profile

        # Verify availability cost monotonicity: dev_lean < balanced < prod_ha
        for workload in WorkloadType:
            for cloud in CloudProvider:
                for posture in SecurityPosture:
                    tier_profiles = [
                        index[(workload, cloud, posture, tier)]
                        for tier in AVAILABILITY_ORDER
                        if (workload, cloud, posture, tier) in index
                    ]
                    for lower, higher in pairwise(tier_profiles):
                        if lower.total_monthly_cost_usd >= higher.total_monthly_cost_usd:
                            raise ValueError(
                                f"Non-monotonic availability pricing for {cloud.value}/"
                                f"{posture.value}: {lower.availability.value} "
                                f"(${lower.total_monthly_cost_usd}) >= "
                                f"{higher.availability.value} (${higher.total_monthly_cost_usd})."
                            )

                # Verify posture cost monotonicity: public_rapid < enterprise_hardened
                for tier in AvailabilityTier:
                    pub_key = (workload, cloud, SecurityPosture.PUBLIC_RAPID, tier)
                    ent_key = (workload, cloud, SecurityPosture.ENTERPRISE_HARDENED, tier)
                    if pub_key in index and ent_key in index:
                        pub_cost = index[pub_key].total_monthly_cost_usd
                        ent_cost = index[ent_key].total_monthly_cost_usd
                        if pub_cost >= ent_cost:
                            raise ValueError(
                                f"enterprise_hardened (${ent_cost}) must cost strictly more than "
                                f"public_rapid (${pub_cost}) for {cloud.value}/{tier.value}."
                            )

        return self

    def get_profile(
        self,
        workload: WorkloadType,
        cloud: CloudProvider,
        posture: SecurityPosture,
        availability: AvailabilityTier,
    ) -> HostingProfile:
        """Retrieve the exact profile matching the 4-tuple intent key."""
        for profile in self.profiles:
            if (
                profile.workload == workload
                and profile.cloud == cloud
                and profile.posture == posture
                and profile.availability == availability
            ):
                return profile
        raise KeyError(
            f"No profile found for workload={workload.value}, cloud={cloud.value}, "
            f"posture={posture.value}, availability={availability.value}."
        )

    def filter_profiles(
        self,
        *,
        workload: WorkloadType | None = None,
        cloud: CloudProvider | None = None,
        posture: SecurityPosture | None = None,
        availability: AvailabilityTier | None = None,
    ) -> tuple[HostingProfile, ...]:
        """Filter profiles deterministically while preserving catalog order."""
        return tuple(
            profile
            for profile in self.profiles
            if (workload is None or profile.workload == workload)
            and (cloud is None or profile.cloud == cloud)
            and (posture is None or profile.posture == posture)
            and (availability is None or profile.availability == availability)
        )


class IntentRequest(BaseModel):
    """Validated user or AI agent infrastructure intent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    workload: WorkloadType = WorkloadType.THREE_TIER_WEB
    cloud: CloudProvider
    posture: SecurityPosture
    budget_usd: StrictUSD
    availability: AvailabilityTier = AvailabilityTier.BALANCED
    region_override: str | None = None
    environment_name: str = Field(default="main", min_length=1)

    @model_validator(mode="after")
    def _validate_positive_budget(self) -> IntentRequest:
        if self.budget_usd <= Decimal("0.00"):
            raise ValueError("budget_usd must be strictly greater than 0.00.")
        if self.region_override is not None and not self.region_override.strip():
            raise ValueError("region_override cannot be whitespace-only.")
        return self


class TradeOffOption(BaseModel):
    """Concrete, deterministic remediation path presented when a plan is vetoed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: TradeOffKind
    title: str = Field(min_length=1)
    target_profile_id: str = Field(min_length=1)
    cloud: CloudProvider
    posture: SecurityPosture
    availability: AvailabilityTier
    estimated_monthly_cost_usd: StrictUSD
    budget_delta_usd: StrictUSD
    fits_current_budget: bool
    preserves_security_posture: bool
    dropped_security_controls: tuple[str, ...] = ()
    cli_command: str = Field(min_length=1)
    summary: str = Field(min_length=1)


class FeasiblePlan(BaseModel):
    """Deterministic feasible infrastructure plan ready for rendering."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal[PlanStatus.FEASIBLE] = PlanStatus.FEASIBLE
    exit_code: Literal[0] = 0
    catalog_version: str = Field(min_length=1)
    intent: IntentRequest
    selected_profile: HostingProfile
    effective_region: str = Field(min_length=1)
    estimated_monthly_cost_usd: StrictUSD
    remaining_budget_usd: StrictUSD
    budget_utilization_pct: StrictUSD
    verified_guardrails: tuple[str, ...]


class VetoResult(BaseModel):
    """Fail-closed Constraint Veto explaining exact minimum budget and valid trade-offs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal[PlanStatus.CONSTRAINT_VETO] = PlanStatus.CONSTRAINT_VETO
    exit_code: Literal[2] = 2
    catalog_version: str = Field(min_length=1)
    intent: IntentRequest
    requested_profile: HostingProfile
    minimum_required_budget_usd: StrictUSD
    minimum_posture_budget_usd: StrictUSD
    budget_shortfall_usd: StrictUSD
    enforced_guardrails: tuple[str, ...]
    cost_drivers: tuple[ComponentSpec, ...]
    veto_reason: str = Field(min_length=1)
    trade_offs: tuple[TradeOffOption, ...] = Field(min_length=2, max_length=3)


PlanOutcome = Annotated[FeasiblePlan | VetoResult, Field(discriminator="status")]
