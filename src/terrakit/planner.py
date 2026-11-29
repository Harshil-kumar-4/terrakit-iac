"""Deterministic Decimal constraint solver and fail-closed security posture gate."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Final, Literal

from terrakit.catalog import load_catalog
from terrakit.models import (
    AVAILABILITY_ORDER,
    CENT,
    COMPONENT_CATEGORY_ORDER,
    AvailabilityTier,
    CloudCatalog,
    CloudProvider,
    ComponentSpec,
    FeasiblePlan,
    HostingProfile,
    IntentRequest,
    SecurityPosture,
    TradeOffKind,
    TradeOffOption,
    VetoResult,
)

EXIT_CODE_FEASIBLE: Final[Literal[0]] = 0
EXIT_CODE_VETO: Final[Literal[2]] = 2

_CLOUD_ORDER: Final[tuple[CloudProvider, ...]] = (
    CloudProvider.AZURE,
    CloudProvider.AWS,
    CloudProvider.GCP,
)


def calculate_profile_cost_usd(profile: HostingProfile) -> Decimal:
    """Sum component monthly costs using exact fixed-point Decimal arithmetic."""
    total = sum(
        (component.monthly_cost_usd for component in profile.components),
        start=Decimal("0.00"),
    ).quantize(CENT)
    if total != profile.total_monthly_cost_usd:
        raise ValueError(
            f"Integrity error on {profile.profile_id}: component sum ${total} "
            f"!= declared total ${profile.total_monthly_cost_usd}."
        )
    return total


def _verify_security_gate(intent: IntentRequest, profile: HostingProfile) -> tuple[str, ...]:
    """Fail-closed runtime verification that mandatory security controls are intact."""
    if profile.posture != intent.posture:
        raise ValueError(
            f"Security gate violation: requested posture {intent.posture.value} "
            f"cannot be fulfilled by {profile.posture.value} profile {profile.profile_id}."
        )

    controls = profile.security_controls
    if not (controls.secretless_oidc and controls.tls_enforced):
        raise ValueError(
            f"Security gate violation: profile {profile.profile_id} disabled mandatory "
            "secretless_oidc or tls_enforced guardrails."
        )

    if intent.posture == SecurityPosture.ENTERPRISE_HARDENED and not (
        controls.enable_private_endpoints and controls.enable_waf and controls.enable_kms_cmk
    ):
        raise ValueError(
            f"Security gate violation: enterprise_hardened profile {profile.profile_id} "
            "must enable private_endpoints, waf, and kms_cmk."
        )

    return controls.enabled_guardrails()


def _sort_cost_drivers(components: tuple[ComponentSpec, ...]) -> tuple[ComponentSpec, ...]:
    """Order components deterministically by descending cost, then canonical category order."""
    category_rank = {cat: idx for idx, cat in enumerate(COMPONENT_CATEGORY_ORDER)}
    return tuple(
        sorted(
            components,
            key=lambda comp: (-comp.monthly_cost_usd, category_rank[comp.category]),
        )
    )


def _format_cli_command(
    *,
    cloud: CloudProvider,
    posture: SecurityPosture,
    availability: AvailabilityTier,
    budget_usd: Decimal,
) -> str:
    """Render an exact, copy-pasteable terrakit-iac plan CLI command."""
    # Round up fractional-cent/dollar ceilings to integer USD if needed for clean integer budgets,
    # or emit exact integer when .00 else next whole dollar ceiling so `--budget` (positive int)
    # in the CLI contract always succeeds.
    whole_dollars = budget_usd.to_integral_value(rounding="ROUND_CEILING")
    return (
        f"terrakit-iac plan --cloud {cloud.value} --posture {posture.value} "
        f"--availability {availability.value} --budget {whole_dollars}"
    )


def _make_trade_off(
    *,
    kind: TradeOffKind,
    title: str,
    candidate: HostingProfile,
    intent: IntentRequest,
    summary: str,
    dropped_controls: tuple[str, ...] = (),
) -> TradeOffOption:
    cost = calculate_profile_cost_usd(candidate)
    delta = (cost - intent.budget_usd).quantize(CENT)
    fits = cost <= intent.budget_usd
    effective_cli_budget = intent.budget_usd if fits else cost
    return TradeOffOption(
        kind=kind,
        title=title,
        target_profile_id=candidate.profile_id,
        cloud=candidate.cloud,
        posture=candidate.posture,
        availability=candidate.availability,
        estimated_monthly_cost_usd=cost,
        budget_delta_usd=delta,
        fits_current_budget=fits,
        preserves_security_posture=(candidate.posture == intent.posture),
        dropped_security_controls=dropped_controls,
        cli_command=_format_cli_command(
            cloud=candidate.cloud,
            posture=candidate.posture,
            availability=candidate.availability,
            budget_usd=effective_cli_budget,
        ),
        summary=summary,
    )


def _select_lower_availability_candidate(
    intent: IntentRequest,
    catalog: CloudCatalog,
) -> HostingProfile | None:
    """Find the best lower availability tier on the SAME cloud and posture."""
    requested_idx = AVAILABILITY_ORDER.index(intent.availability)
    if requested_idx == 0:
        return None

    lower_tiers = AVAILABILITY_ORDER[:requested_idx]
    candidates: list[HostingProfile] = []
    for tier in lower_tiers:
        try:
            candidates.append(
                catalog.get_profile(intent.workload, intent.cloud, intent.posture, tier)
            )
        except KeyError:
            continue

    if not candidates:
        return None

    # Prefer the highest resilience tier that fits within the user's current budget;
    # otherwise return the minimum-cost tier (dev_lean) so the user sees the floor.
    fitting = [prof for prof in candidates if prof.total_monthly_cost_usd <= intent.budget_usd]
    if fitting:
        return fitting[-1]
    return candidates[0]


def _select_peer_cloud_same_posture(
    intent: IntentRequest,
    catalog: CloudCatalog,
    *,
    same_availability_only: bool,
) -> HostingProfile | None:
    """Find the lowest-cost peer cloud profile that preserves the requested security posture."""
    cloud_rank = {cloud: idx for idx, cloud in enumerate(_CLOUD_ORDER)}
    peers: list[HostingProfile] = []
    for cloud in _CLOUD_ORDER:
        if cloud == intent.cloud:
            continue
        tiers = (
            (intent.availability,)
            if same_availability_only
            else (intent.availability, AvailabilityTier.DEV_LEAN)
        )
        for tier in dict.fromkeys(tiers):
            try:
                peers.append(catalog.get_profile(intent.workload, cloud, intent.posture, tier))
            except KeyError:
                continue

    if not peers:
        return None

    # Prefer peers at the exact requested availability if they fit the budget;
    # otherwise pick the strictly lowest monthly cost (tie-broken by canonical cloud order).
    exact_tier_fitting = [
        prof
        for prof in peers
        if prof.availability == intent.availability
        and prof.total_monthly_cost_usd <= intent.budget_usd
    ]
    if exact_tier_fitting:
        exact_tier_fitting.sort(
            key=lambda prof: (prof.total_monthly_cost_usd, cloud_rank[prof.cloud])
        )
        return exact_tier_fitting[0]

    peers.sort(
        key=lambda prof: (
            prof.total_monthly_cost_usd,
            AVAILABILITY_ORDER.index(prof.availability),
            cloud_rank[prof.cloud],
        )
    )
    return peers[0]


def _select_explicit_relaxed_posture_candidate(
    intent: IntentRequest,
    catalog: CloudCatalog,
) -> HostingProfile | None:
    """Select a public_rapid profile on the same cloud for explicit non-prod opt-in only."""
    if intent.posture != SecurityPosture.ENTERPRISE_HARDENED:
        return None

    max_idx = AVAILABILITY_ORDER.index(intent.availability)
    candidates: list[HostingProfile] = []
    for tier in AVAILABILITY_ORDER[: max_idx + 1]:
        try:
            candidates.append(
                catalog.get_profile(
                    intent.workload,
                    intent.cloud,
                    SecurityPosture.PUBLIC_RAPID,
                    tier,
                )
            )
        except KeyError:
            continue

    if not candidates:
        return None

    fitting = [prof for prof in candidates if prof.total_monthly_cost_usd <= intent.budget_usd]
    if fitting:
        return fitting[-1]
    return candidates[0]


def _build_trade_offs(
    intent: IntentRequest,
    catalog: CloudCatalog,
    requested_profile: HostingProfile,
) -> tuple[TradeOffOption, ...]:
    """Construct 2-3 deterministic, non-overlapping trade-offs for a vetoed intent."""
    options: list[TradeOffOption] = []
    seen_profiles: set[tuple[TradeOffKind, str]] = set()

    required_cost = calculate_profile_cost_usd(requested_profile)
    shortfall = (required_cost - intent.budget_usd).quantize(CENT)

    # Option 1: Always show the exact budget needed to fulfill the requested topology intact.
    raise_opt = _make_trade_off(
        kind=TradeOffKind.RAISE_BUDGET,
        title=(
            f"Raise monthly budget to ${required_cost} (+${shortfall}/mo) "
            f"to keep {intent.cloud.value}/{intent.posture.value}/{intent.availability.value}"
        ),
        candidate=requested_profile,
        intent=intent,
        summary=(
            f"Preserves {intent.posture.value} security controls and "
            f"{intent.availability.value} availability on {intent.cloud.value} "
            "with zero compromises."
        ),
    )
    options.append(raise_opt)
    seen_profiles.add((raise_opt.kind, raise_opt.target_profile_id))

    # Option 2: Lower availability on the SAME cloud & SAME security posture (if available).
    lower_avail = _select_lower_availability_candidate(intent, catalog)
    if lower_avail is not None:
        lower_cost = lower_avail.total_monthly_cost_usd
        fits_note = (
            f"fits within your ${intent.budget_usd}/mo budget"
            if lower_cost <= intent.budget_usd
            else f"reduces minimum {intent.posture.value} spend to ${lower_cost}/mo"
        )
        opt = _make_trade_off(
            kind=TradeOffKind.LOWER_AVAILABILITY,
            title=(
                f"Keep {intent.posture.value} on {intent.cloud.value} at "
                f"{lower_avail.availability.value} (${lower_avail.total_monthly_cost_usd}/mo)"
            ),
            candidate=lower_avail,
            intent=intent,
            summary=(
                f"Retains all {intent.posture.value} guardrails on {intent.cloud.value} while "
                f"stepping availability from {intent.availability.value} to "
                f"{lower_avail.availability.value} ({fits_note})."
            ),
        )
        options.append(opt)
        seen_profiles.add((opt.kind, opt.target_profile_id))

    # Check if a peer cloud can preserve the exact security posture AND fit the current budget
    # (or provide a second posture-preserving path when already at dev_lean).
    peer_same_tier = _select_peer_cloud_same_posture(
        intent,
        catalog,
        same_availability_only=True,
    )
    peer_any_tier = _select_peer_cloud_same_posture(
        intent,
        catalog,
        same_availability_only=False,
    )

    if (
        peer_same_tier is not None
        and peer_same_tier.total_monthly_cost_usd <= intent.budget_usd
        and len(options) < 3
    ):
        opt = _make_trade_off(
            kind=TradeOffKind.SWITCH_CLOUD,
            title=(
                f"Switch cloud to {peer_same_tier.cloud.value} keeping "
                f"{intent.posture.value}/{peer_same_tier.availability.value} "
                f"(${peer_same_tier.total_monthly_cost_usd}/mo)"
            ),
            candidate=peer_same_tier,
            intent=intent,
            summary=(
                f"Fits within your ${intent.budget_usd}/mo budget on {peer_same_tier.cloud.value} "
                f"without relaxing {intent.posture.value} or {intent.availability.value}."
            ),
        )
        options.append(opt)
        seen_profiles.add((opt.kind, opt.target_profile_id))
    elif len(options) == 1 and peer_any_tier is not None:
        opt = _make_trade_off(
            kind=TradeOffKind.SWITCH_CLOUD,
            title=(
                f"Evaluate {peer_any_tier.cloud.value} {intent.posture.value}/"
                f"{peer_any_tier.availability.value} (${peer_any_tier.total_monthly_cost_usd}/mo)"
            ),
            candidate=peer_any_tier,
            intent=intent,
            summary=(
                f"Lowest-cost peer cloud preserving full {intent.posture.value} isolation "
                f"(${peer_any_tier.total_monthly_cost_usd}/mo on {peer_any_tier.cloud.value})."
            ),
        )
        options.append(opt)
        seen_profiles.add((opt.kind, opt.target_profile_id))

    # Final slot (if < 3 options):
    # - For enterprise_hardened: show explicit non-prod posture relaxation warning.
    # - For public_rapid: show lowest-cost peer cloud if not already included.
    if len(options) < 3 and intent.posture == SecurityPosture.ENTERPRISE_HARDENED:
        relaxed = _select_explicit_relaxed_posture_candidate(intent, catalog)
        if relaxed is not None:
            requested_set = set(requested_profile.security_controls.enabled_guardrails())
            relaxed_set = set(relaxed.security_controls.enabled_guardrails())
            dropped = tuple(
                ctrl
                for ctrl in requested_profile.security_controls.enabled_guardrails()
                if ctrl in (requested_set - relaxed_set)
            )
            opt = _make_trade_off(
                kind=TradeOffKind.RELAX_POSTURE_EXPLICIT,
                title=(
                    f"Explicitly switch to public_rapid/{relaxed.availability.value} on "
                    f"{relaxed.cloud.value} (${relaxed.total_monthly_cost_usd}/mo — non-prod only)"
                ),
                candidate=relaxed,
                intent=intent,
                dropped_controls=dropped,
                summary=(
                    "WARNING: Removes Private Endpoints, Managed WAF, and Customer-Managed KMS "
                    "keys. Requires explicit --posture public_rapid opt-in for non-regulated dev."
                ),
            )
            options.append(opt)
            seen_profiles.add((opt.kind, opt.target_profile_id))

    if len(options) < 3 and peer_any_tier is not None:
        key = (TradeOffKind.SWITCH_CLOUD, peer_any_tier.profile_id)
        if key not in seen_profiles:
            opt = _make_trade_off(
                kind=TradeOffKind.SWITCH_CLOUD,
                title=(
                    f"Switch cloud to {peer_any_tier.cloud.value} "
                    f"{peer_any_tier.posture.value}/{peer_any_tier.availability.value} "
                    f"(${peer_any_tier.total_monthly_cost_usd}/mo)"
                ),
                candidate=peer_any_tier,
                intent=intent,
                summary=(
                    f"Alternative {peer_any_tier.posture.value} topology on "
                    f"{peer_any_tier.cloud.value} at ${peer_any_tier.total_monthly_cost_usd}/mo."
                ),
            )
            options.append(opt)
            seen_profiles.add(key)

    return tuple(options[:3])


def solve_plan(
    intent: IntentRequest,
    catalog: CloudCatalog | None = None,
) -> FeasiblePlan | VetoResult:
    """ deterministically evaluate cloud, security posture, availability, and budget constraints."""
    active_catalog = catalog if catalog is not None else load_catalog()
    profile = active_catalog.get_profile(
        intent.workload,
        intent.cloud,
        intent.posture,
        intent.availability,
    )

    guardrails = _verify_security_gate(intent, profile)
    estimated_cost = calculate_profile_cost_usd(profile)

    if estimated_cost <= intent.budget_usd:
        remaining = (intent.budget_usd - estimated_cost).quantize(CENT)
        utilization = ((estimated_cost * Decimal("100")) / intent.budget_usd).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )
        effective_region = (
            intent.region_override.strip()
            if intent.region_override is not None
            else profile.default_region
        )
        return FeasiblePlan(
            catalog_version=active_catalog.catalog_version,
            intent=intent,
            selected_profile=profile,
            effective_region=effective_region,
            estimated_monthly_cost_usd=estimated_cost,
            remaining_budget_usd=remaining,
            budget_utilization_pct=utilization,
            verified_guardrails=guardrails,
        )

    # Hard Constraint Veto: budget cannot support the requested topology without breaking contract.
    same_posture_profiles = active_catalog.filter_profiles(
        workload=intent.workload,
        cloud=intent.cloud,
        posture=intent.posture,
    )
    min_posture_budget = min(
        calculate_profile_cost_usd(candidate) for candidate in same_posture_profiles
    )
    shortfall = (estimated_cost - intent.budget_usd).quantize(CENT)

    if intent.posture == SecurityPosture.ENTERPRISE_HARDENED:
        veto_reason = (
            f"Hard Constraint Veto: {intent.cloud.value}/{intent.posture.value}/"
            f"{intent.availability.value} requires ${estimated_monthly_str(estimated_cost)}/mo "
            f"(budget: ${estimated_monthly_str(intent.budget_usd)}/mo; shortfall: "
            f"${estimated_monthly_str(shortfall)}/mo). Terrakit refuses to silently drop "
            "Private Endpoints, Managed WAF, or Customer-Managed KMS keys. The minimum viable "
            f"{intent.posture.value} budget on {intent.cloud.value} (dev_lean) is "
            f"${estimated_monthly_str(min_posture_budget)}/mo."
        )
    else:
        veto_reason = (
            f"Hard Constraint Veto: {intent.cloud.value}/{intent.posture.value}/"
            f"{intent.availability.value} requires ${estimated_monthly_str(estimated_cost)}/mo "
            f"(budget: ${estimated_monthly_str(intent.budget_usd)}/mo; shortfall: "
            f"${estimated_monthly_str(shortfall)}/mo). Minimum {intent.posture.value} budget "
            f"on {intent.cloud.value} (dev_lean) is "
            f"${estimated_monthly_str(min_posture_budget)}/mo."
        )

    trade_offs = _build_trade_offs(intent, active_catalog, profile)
    return VetoResult(
        catalog_version=active_catalog.catalog_version,
        intent=intent,
        requested_profile=profile,
        minimum_required_budget_usd=estimated_cost,
        minimum_posture_budget_usd=min_posture_budget,
        budget_shortfall_usd=shortfall,
        enforced_guardrails=guardrails,
        cost_drivers=_sort_cost_drivers(profile.components),
        veto_reason=veto_reason,
        trade_offs=trade_offs,
    )


def estimated_monthly_str(amount: Decimal) -> str:
    """Format a USD Decimal consistently with two decimal digits."""
    return f"{amount.quantize(CENT):.2f}"
