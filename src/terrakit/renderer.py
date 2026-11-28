"""Byte-deterministic artifact renderers for terraform.tfvars.json and DECISION_REPORT.md."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from terrakit.models import CENT, FeasiblePlan, HostingProfile, VetoResult

TFVARS_FILENAME = "terraform.tfvars.json"
DECISION_REPORT_FILENAME = "DECISION_REPORT.md"


def _fmt_usd(amount: Decimal) -> str:
    return f"{amount.quantize(CENT):.2f}"


def _fmt_signed_usd(amount: Decimal) -> str:
    quantized = amount.quantize(CENT)
    if quantized > Decimal("0.00"):
        return f"+${quantized:.2f}"
    if quantized < Decimal("0.00"):
        return f"-${abs(quantized):.2f}"
    return "$0.00"


def build_tfvars_dict(plan: FeasiblePlan) -> dict[str, Any]:
    """Build a canonical, secretless, float-free dictionary for terraform.tfvars.json."""
    profile: HostingProfile = plan.selected_profile
    controls = profile.security_controls

    component_skus = {comp.category.value: comp.sku for comp in profile.components}
    component_services = {comp.category.value: comp.service for comp in profile.components}
    component_costs = {
        comp.category.value: _fmt_usd(comp.monthly_cost_usd) for comp in profile.components
    }

    return {
        "availability_tier": profile.availability.value,
        "backup_retention_days": profile.backup_retention_days,
        "cloud": profile.cloud.value,
        "component_monthly_costs_usd": component_costs,
        "component_services": component_services,
        "component_skus": component_skus,
        "enable_kms_cmk": controls.enable_kms_cmk,
        "enable_private_endpoints": controls.enable_private_endpoints,
        "enable_waf": controls.enable_waf,
        "environment_name": plan.intent.environment_name,
        "high_availability": profile.high_availability,
        "max_replicas": profile.max_replicas,
        "min_replicas": profile.min_replicas,
        "region": plan.effective_region,
        "secretless_oidc": controls.secretless_oidc,
        "security_posture": profile.posture.value,
        "stack_path": profile.stack_path,
        "terrakit_metadata": {
            "budget_usd": _fmt_usd(plan.intent.budget_usd),
            "budget_utilization_pct": _fmt_usd(plan.budget_utilization_pct),
            "catalog_version": plan.catalog_version,
            "estimated_monthly_cost_usd": _fmt_usd(plan.estimated_monthly_cost_usd),
            "profile_id": profile.profile_id,
            "remaining_budget_usd": _fmt_usd(plan.remaining_budget_usd),
            "status": plan.status.value,
        },
        "tls_enforced": controls.tls_enforced,
        "workload": profile.workload.value,
    }


def render_tfvars_json(plan: FeasiblePlan) -> str:
    """Serialize a FeasiblePlan into byte-deterministic terraform.tfvars.json text."""
    payload = build_tfvars_dict(plan)
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _render_feasible_report_md(plan: FeasiblePlan) -> str:
    profile = plan.selected_profile
    controls = profile.security_controls

    pe_policy = (
        "Mandatory under enterprise_hardened"
        if controls.enable_private_endpoints
        else "Not required under public_rapid"
    )
    waf_policy = (
        "Mandatory under enterprise_hardened"
        if controls.enable_waf
        else "Not required under public_rapid"
    )
    kms_policy = (
        "Mandatory under enterprise_hardened"
        if controls.enable_kms_cmk
        else "Cloud-managed keys under public_rapid"
    )

    lines: list[str] = [
        "# Terrakit Architecture Decision Report",
        "",
        f"> **Verdict:** `FEASIBLE` (exit code `0`) | **Profile:** `{profile.profile_id}` | "
        f"**Catalog:** `v{plan.catalog_version}`",
        "",
        "## 1. Executive Summary",
        "",
        "| Attribute | Value |",
        "| :--- | :--- |",
        f"| **Workload** | `{profile.workload.value}` |",
        f"| **Cloud Provider** | `{profile.cloud.value}` |",
        f"| **Target Region** | `{plan.effective_region}` |",
        f"| **Environment** | `{plan.intent.environment_name}` |",
        f"| **Security Posture** | `{profile.posture.value}` |",
        f"| **Availability Tier** | `{profile.availability.value}` |",
        f"| **Blueprint Stack** | `{profile.stack_path}` |",
        f"| **Estimated Monthly Spend** | `${_fmt_usd(plan.estimated_monthly_cost_usd)}/mo` |",
        f"| **Monthly Budget Ceiling** | `${_fmt_usd(plan.intent.budget_usd)}/mo` |",
        f"| **Remaining Headroom** | `${_fmt_usd(plan.remaining_budget_usd)}/mo` |",
        f"| **Budget Utilization** | `{_fmt_usd(plan.budget_utilization_pct)}%` |",
        "",
        f"**Topology Summary:** {profile.summary}",
        "",
        "## 2. Security & Identity Guardrails",
        "",
        "| Control | Status | Policy Contract |",
        "| :--- | :--- | :--- |",
        f"| **Private Endpoints / Isolated VPC** | "
        f"`{'ENABLED' if controls.enable_private_endpoints else 'DISABLED'}` | {pe_policy} |",
        f"| **Managed WAF at Edge** | "
        f"`{'ENABLED' if controls.enable_waf else 'DISABLED'}` | {waf_policy} |",
        f"| **Customer-Managed KMS Keys (CMK)** | "
        f"`{'ENABLED' if controls.enable_kms_cmk else 'DISABLED'}` | {kms_policy} |",
        f"| **Secretless OIDC / Managed Identity** | "
        f"`{'ENABLED' if controls.secretless_oidc else 'DISABLED'}` | "
        "Non-negotiable invariant (zero static credentials in tfvars) |",
        f"| **TLS Enforced in Transit** | "
        f"`{'ENABLED' if controls.tls_enforced else 'DISABLED'}` | "
        "Non-negotiable invariant across edge and data planes |",
        "",
        "## 3. Component SKU & Monthly Cost Breakdown",
        "",
        "| Layer | Service | SKU | Monthly Cost (USD) | Notes |",
        "| :--- | :--- | :--- | ---: | :--- |",
    ]

    for comp in profile.components:
        lines.append(
            f"| `{comp.category.value}` | {comp.service} | `{comp.sku}` | "
            f"`${_fmt_usd(comp.monthly_cost_usd)}` | {comp.description} |"
        )

    lines.extend(
        [
            f"| **TOTAL** | **6 Managed Layers** | **`{profile.profile_id}`** | "
            f"**`${_fmt_usd(plan.estimated_monthly_cost_usd)}`** | "
            "Exact fixed-point `Decimal` sum (730h baseline) |",
            "",
            "## 4. Resilience & Scaling Contract",
            "",
            f"- **High Availability (Multi-AZ / Regional HA):** "
            f"`{str(profile.high_availability).lower()}`",
            f"- **Replica Bounds:** `min_replicas={profile.min_replicas}`, "
            f"`max_replicas={profile.max_replicas}`",
            f"- **Automated Backup / PITR Retention:** `{profile.backup_retention_days} days`",
            "",
            "## 5. Architectural Rationale",
            "",
        ]
    )

    for reason in profile.rationale:
        lines.append(f"- {reason}")

    lines.extend(
        [
            "",
            "## 6. Next Steps (Execution)",
            "",
            "```bash",
            f"cd {profile.stack_path}",
            "tofu init -backend=false",
            "tofu validate",
            f"# Apply using the generated {TFVARS_FILENAME} only after human review",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def _render_veto_report_md(veto: VetoResult) -> str:
    profile = veto.requested_profile
    lines: list[str] = [
        "# Terrakit Constraint Veto Report",
        "",
        f"> **Verdict:** `CONSTRAINT_VETO` (exit code `2`) | **Requested Profile:** "
        f"`{profile.profile_id}` | **Catalog:** `v{veto.catalog_version}`",
        "",
        "## 1. Veto Summary",
        "",
        veto.veto_reason,
        "",
        "| Financial Constraint | Amount (USD/mo) |",
        "| :--- | ---: |",
        f"| **Declared Budget Ceiling** | `${_fmt_usd(veto.intent.budget_usd)}` |",
        f"| **Minimum Required for Requested Topology** | "
        f"`${_fmt_usd(veto.minimum_required_budget_usd)}` |",
        f"| **Exact Budget Shortfall** | `+$"
        f"{_fmt_usd(veto.budget_shortfall_usd)}` |",
        f"| **Minimum Posture Floor on `{veto.intent.cloud.value}` (`dev_lean`)** | "
        f"`${_fmt_usd(veto.minimum_posture_budget_usd)}` |",
        "",
        "## 2. Protected Security Controls (Never Silently Dropped)",
        "",
    ]

    for guardrail in veto.enforced_guardrails:
        lines.append(f"- `{guardrail}`")

    lines.extend(
        [
            "",
            "## 3. Primary Cost Drivers",
            "",
            "| Layer | Service | SKU | Monthly Cost (USD) |",
            "| :--- | :--- | :--- | ---: |",
        ]
    )

    for driver in veto.cost_drivers:
        lines.append(
            f"| `{driver.category.value}` | {driver.service} | `{driver.sku}` | "
            f"`${_fmt_usd(driver.monthly_cost_usd)}` |"
        )

    lines.extend(
        [
            "",
            "## 4. Closest Valid Trade-Offs",
            "",
            "| Option | Topology | Est. Cost | Delta vs Budget | Posture Preserved | Command |",
            "| :--- | :--- | ---: | ---: | :--- | :--- |",
        ]
    )

    for idx, opt in enumerate(veto.trade_offs, start=1):
        preserved = "YES" if opt.preserves_security_posture else "NO (Explicit opt-in)"
        lines.append(
            f"| `{idx}` | `{opt.cloud.value}/{opt.posture.value}/{opt.availability.value}` | "
            f"`${_fmt_usd(opt.estimated_monthly_cost_usd)}` | "
            f"`{_fmt_signed_usd(opt.budget_delta_usd)}` | {preserved} | `{opt.cli_command}` |"
        )

    lines.append("")
    return "\n".join(lines)


def render_decision_report_md(outcome: FeasiblePlan | VetoResult) -> str:
    """Render a byte-deterministic DECISION_REPORT.md for a FeasiblePlan or VetoResult."""
    if isinstance(outcome, FeasiblePlan):
        return _render_feasible_report_md(outcome)
    return _render_veto_report_md(outcome)


def write_plan_artifacts(plan: FeasiblePlan, out_dir: Path) -> tuple[Path, Path]:
    """Write byte-deterministic terraform.tfvars.json and DECISION_REPORT.md to out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tfvars_path = out_dir / TFVARS_FILENAME
    report_path = out_dir / DECISION_REPORT_FILENAME

    tfvars_text = render_tfvars_json(plan)
    report_text = render_decision_report_md(plan)

    with tfvars_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(tfvars_text)
    with report_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(report_text)

    return tfvars_path, report_path
