"""Calm, coding-agent inspired Rich UI following the FinOps-story color palette.

Palette tokens derive directly from `https://harshil-kumar-4.github.io/FinOps-story/styles.css`,
toned for effortless terminal scanning: open whitespace, hairline horizontal rules, soft
jewel accents, and zero heavy nested box clutter or glaring inverted blocks.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final

from rich import box
from rich.console import Console, RenderableType
from rich.padding import Padding
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

from terrakit.models import (
    CENT,
    CloudCatalog,
    CloudProvider,
    FeasiblePlan,
    SecurityControls,
    SecurityPosture,
    VetoResult,
)
from terrakit.validator import CheckStatus, StackValidationResult


class ThemeMode(StrEnum):
    """Supported FinOps-story visual themes."""

    DARK = "dark"
    LIGHT = "light"


@dataclass(frozen=True)
class FinOpsPalette:
    """Muted, low-glare terminal tokens mapped from FinOps-story styles.css."""

    primary: str
    primary_soft: str
    emerald: str
    coral: str
    violet: str
    teal: str
    amber: str
    crimson: str
    sky: str
    text_primary: str
    text_secondary: str
    text_muted: str
    border: str
    border_strong: str


# Softened dark-mode tokens derived from FinOps-story [data-theme="dark"]
DARK_PALETTE: Final[FinOpsPalette] = FinOpsPalette(
    primary="#818CF8",
    primary_soft="#6370FF",
    emerald="#6EE7B7",
    coral="#FDBA74",
    violet="#C4B5FD",
    teal="#5EEAD4",
    amber="#FCD34D",
    crimson="#FDA4AF",
    sky="#7DD3FC",
    text_primary="#E2E8F0",
    text_secondary="#CBD5E1",
    text_muted="#94A3B8",
    border="#232F46",
    border_strong="#334155",
)

# Balanced light-mode tokens derived from FinOps-story [data-theme="light"]
LIGHT_PALETTE: Final[FinOpsPalette] = FinOpsPalette(
    primary="#3645F5",
    primary_soft="#2936D9",
    emerald="#16A34A",
    coral="#EA580C",
    violet="#7C3AED",
    teal="#0D9488",
    amber="#D97706",
    crimson="#E11D48",
    sky="#0284C7",
    text_primary="#0F172A",
    text_secondary="#475569",
    text_muted="#64748B",
    border="#E2E8F0",
    border_strong="#CBD5E1",
)


@dataclass(frozen=True)
class Glyphs:
    """Terminal-safe glyphs that degrade cleanly on non-UTF8 Windows pipes."""

    diamond: str
    dot: str
    check: str
    cross: str
    arrow: str
    pointer: str
    bar_full: str
    bar_empty: str
    bullet: str
    warn: str
    dash: str


_UNICODE_GLYPHS: Final[Glyphs] = Glyphs(
    diamond="◆",
    dot="●",
    check="✓",
    cross="✗",
    arrow="→",
    pointer="▸",
    bar_full="━",
    bar_empty="─",
    bullet="·",
    warn="!",
    dash="—",
)

_ASCII_GLYPHS: Final[Glyphs] = Glyphs(
    diamond="*",
    dot="o",
    check="+",
    cross="x",
    arrow="->",
    pointer=">",
    bar_full="=",
    bar_empty="-",
    bullet=".",
    warn="!",
    dash="-",
)


def get_palette(mode: ThemeMode) -> FinOpsPalette:
    """Return the FinOps-story palette for the requested theme mode."""
    return DARK_PALETTE if mode == ThemeMode.DARK else LIGHT_PALETTE


def glyphs_for(console: Console) -> Glyphs:
    """Pick clean Unicode or ASCII fallback glyphs matching the active console encoding."""
    encoding = (console.encoding or "").lower()
    return _UNICODE_GLYPHS if "utf" in encoding else _ASCII_GLYPHS


def create_console(
    theme_mode: ThemeMode = ThemeMode.DARK,
    *,
    stderr: bool = False,
) -> Console:
    """Create a Rich Console configured with the calm FinOps-story theme."""
    palette = get_palette(theme_mode)
    rich_theme = Theme(
        {
            "primary": palette.primary,
            "emerald": palette.emerald,
            "coral": palette.coral,
            "violet": palette.violet,
            "teal": palette.teal,
            "amber": palette.amber,
            "crimson": palette.crimson,
            "sky": palette.sky,
            "muted": palette.text_muted,
        }
    )
    return Console(theme=rich_theme, stderr=stderr, highlight=False, soft_wrap=False)


def _fmt_usd(amount: Decimal) -> str:
    return f"${amount.quantize(CENT):.2f}"


def _make_bar(
    ratio: Decimal,
    *,
    width: int,
    fill_color: str,
    empty_color: str,
    g: Glyphs,
) -> Text:
    clamped = max(Decimal("0"), min(Decimal("1"), ratio))
    filled = int((clamped * Decimal(width)).to_integral_value(rounding=ROUND_HALF_UP))
    empty = max(0, width - filled)
    bar = Text()
    if filled > 0:
        bar.append(g.bar_full * filled, style=fill_color)
    if empty > 0:
        bar.append(g.bar_empty * empty, style=empty_color)
    return bar


def _print_header(
    console: Console,
    *,
    palette: FinOpsPalette,
    version: str,
    catalog_version: str | None = None,
    section: str | None = None,
) -> None:
    g = glyphs_for(console)
    line = Text()
    line.append(f"  {g.diamond} ", style=palette.primary)
    line.append("terrakit-iac", style=f"bold {palette.text_primary}")
    line.append(f" v{version}", style=palette.text_muted)
    if catalog_version is not None:
        line.append(f"  {g.bullet}  catalog v{catalog_version}", style=palette.text_muted)
    if section is not None:
        line.append(f"  {g.bullet}  ", style=palette.border_strong)
        line.append(section, style=palette.primary)

    console.print()
    console.print(line)
    console.print(Rule(style=palette.border))


def _print_section_label(
    console: Console,
    label: str,
    *,
    palette: FinOpsPalette,
) -> None:
    console.print()
    console.print(Text(f"  {label}", style=f"bold {palette.text_muted}"))


def _print_guardrails_line(
    console: Console,
    controls: SecurityControls,
    *,
    palette: FinOpsPalette,
    locked: bool = False,
) -> None:
    g = glyphs_for(console)
    items: tuple[tuple[str, bool], ...] = (
        ("Private Endpoints", controls.enable_private_endpoints),
        ("WAF", controls.enable_waf),
        ("KMS CMK", controls.enable_kms_cmk),
        ("Secretless OIDC", controls.secretless_oidc),
        ("TLS", controls.tls_enforced),
    )

    line = Text()
    prefix = "  Protected controls  " if locked else "  Guardrails          "
    line.append(prefix, style=palette.text_muted)
    for idx, (name, enabled) in enumerate(items):
        if idx > 0:
            line.append("   ", style=palette.text_muted)
        if enabled:
            icon_style = palette.violet if locked else palette.emerald
            line.append(f"{g.check} ", style=icon_style)
            line.append(name, style=palette.text_secondary)
        else:
            line.append(f"{g.dash} {name}", style=palette.border_strong)
    console.print(line)


def render_home_screen(
    console: Console,
    *,
    version: str,
    catalog: CloudCatalog,
    theme_mode: ThemeMode = ThemeMode.DARK,
) -> None:
    """Render a calm, coding-agent style landing prompt and command directory."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)

    _print_header(
        console,
        palette=palette,
        version=version,
        catalog_version=catalog.catalog_version,
        section="Constraint-Driven Multi-Cloud IaC Planner",
    )

    console.print(
        Padding(
            Text.assemble(
                ("AI gathers intent. ", palette.text_secondary),
                ("Deterministic Python calculates. ", palette.teal),
                ("Hard policy gates decide.", palette.violet),
            ),
            (1, 0, 1, 2),
        )
    )

    cmd_table = Table(
        box=box.SIMPLE,
        border_style=palette.border,
        header_style=palette.text_muted,
        expand=True,
        padding=(0, 1),
    )
    cmd_table.add_column("Command", style=palette.primary, no_wrap=True)
    cmd_table.add_column("Description", style=palette.text_secondary)

    cmd_table.add_row(
        "terrakit-iac interactive",
        "Guided arrow-key planner with live trade-off navigation",
    )
    cmd_table.add_row(
        "terrakit-iac plan",
        "Solve constraints and write terraform.tfvars.json + DECISION_REPORT.md",
    )
    cmd_table.add_row(
        "terrakit-iac explain",
        "Dry-run cost and security rationale without writing files",
    )
    cmd_table.add_row(
        "terrakit-iac catalog",
        "Browse all 18 Azure, AWS, and GCP profiles side by side",
    )
    cmd_table.add_row(
        "terrakit-iac validate",
        "Validate OpenTofu/Terraform blueprint stacks and tfvars contracts",
    )
    cmd_table.add_row(
        "terrakit-iac init-skill",
        "Install portable SKILL.md into any repository",
    )

    console.print(Padding(cmd_table, (0, 2, 0, 1)))
    console.print(
        Padding(
            Text.assemble(
                (f"{g.pointer} Start with ", palette.text_muted),
                ("terrakit-iac interactive", f"bold {palette.sky}"),
                ("  or  ", palette.text_muted),
                ("terrakit-iac --help", palette.text_secondary),
            ),
            (0, 0, 1, 2),
        )
    )


def render_feasible_dashboard(
    console: Console,
    plan: FeasiblePlan,
    *,
    version: str,
    theme_mode: ThemeMode = ThemeMode.DARK,
    artifacts: tuple[Path, Path] | None = None,
    dry_run: bool = False,
) -> None:
    """Render a clean, low-glare Feasible Plan report."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)
    profile = plan.selected_profile
    utilization_ratio = plan.budget_utilization_pct / Decimal("100")
    tight = plan.budget_utilization_pct >= Decimal("85.00")
    meter_color = palette.amber if tight else palette.emerald

    _print_header(
        console,
        palette=palette,
        version=version,
        catalog_version=plan.catalog_version,
        section="Dry-Run" if dry_run else "Plan",
    )

    # Single calm summary card
    verdict_line = Text()
    verdict_line.append(f"{g.dot} ", style=f"bold {palette.emerald}")
    verdict_line.append("FEASIBLE", style=f"bold {palette.emerald}")
    verdict_line.append(
        "  (dry-run)" if dry_run else "  (exit 0)",
        style=palette.text_muted,
    )
    verdict_line.append(f"   {g.bullet}   ", style=palette.border_strong)
    verdict_line.append(profile.cloud.value, style=f"bold {palette.sky}")
    verdict_line.append(
        f" / {profile.posture.value} / {profile.availability.value}",
        style=palette.text_primary,
    )
    verdict_line.append(f"   {g.bullet}   {plan.effective_region}", style=palette.text_muted)

    metrics = Table.grid(expand=True, padding=(0, 3))
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)

    metrics.add_row(
        Text("Estimated", style=palette.text_muted),
        Text("Budget", style=palette.text_muted),
        Text("Headroom", style=palette.text_muted),
        Text("Resilience", style=palette.text_muted),
    )
    ha_text = "Multi-AZ HA" if profile.high_availability else "Single-AZ"
    metrics.add_row(
        Text(f"{_fmt_usd(plan.estimated_monthly_cost_usd)}/mo", style=f"bold {palette.teal}"),
        Text(f"{_fmt_usd(plan.intent.budget_usd)}/mo", style=palette.text_primary),
        Text(f"+{_fmt_usd(plan.remaining_budget_usd)}/mo", style=meter_color),
        Text(
            f"{ha_text}, {profile.min_replicas}-{profile.max_replicas}x, "
            f"{profile.backup_retention_days}d PITR",
            style=palette.text_secondary,
        ),
    )

    bar_line = Text()
    bar_line.append("Budget used  ", style=palette.text_muted)
    bar_line.append_text(
        _make_bar(
            utilization_ratio,
            width=24,
            fill_color=meter_color,
            empty_color=palette.border_strong,
            g=g,
        )
    )
    bar_line.append(f"  {plan.budget_utilization_pct:.1f}%", style=meter_color)

    card_table = Table.grid(expand=True)
    card_table.add_row(verdict_line)
    card_table.add_row(Text(profile.summary, style=palette.text_secondary))
    card_table.add_row(Text(""))
    card_table.add_row(metrics)
    card_table.add_row(Text(""))
    card_table.add_row(bar_line)

    console.print(
        Padding(
            Panel(
                card_table,
                box=box.ROUNDED,
                border_style=palette.border_strong,
                padding=(1, 2),
            ),
            (1, 2, 0, 2),
        )
    )

    console.print()
    _print_guardrails_line(console, profile.security_controls, palette=palette, locked=False)

    # Clean open cost table (no outer box)
    _print_section_label(console, "COST BREAKDOWN", palette=palette)
    bom = Table(
        box=box.SIMPLE,
        border_style=palette.border,
        header_style=palette.text_muted,
        expand=True,
        show_footer=True,
        footer_style=f"bold {palette.teal}",
        padding=(0, 1),
    )
    bom.add_column("Layer", style=palette.text_muted, no_wrap=True, footer="Total")
    bom.add_column("Service & SKU", ratio=3, footer=profile.profile_id)
    bom.add_column("Share", justify="right", no_wrap=True, footer="100%")
    bom.add_column(
        "Monthly",
        justify="right",
        no_wrap=True,
        footer=_fmt_usd(plan.estimated_monthly_cost_usd),
    )

    total_cost = plan.estimated_monthly_cost_usd
    for comp in profile.components:
        share_pct = (
            (comp.monthly_cost_usd / total_cost * Decimal("100")).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
            if total_cost > Decimal("0.00")
            else Decimal("0")
        )
        svc = Text()
        svc.append(comp.service, style=palette.text_primary)
        svc.append(f"  {g.bullet}  ", style=palette.border_strong)
        svc.append(comp.sku, style=palette.teal)

        bom.add_row(
            comp.category.value,
            svc,
            Text(f"{share_pct}%", style=palette.text_muted),
            Text(_fmt_usd(comp.monthly_cost_usd), style=palette.text_primary),
        )

    console.print(Padding(bom, (0, 2, 0, 1)))

    # Clean rationale bullets
    _print_section_label(console, "RATIONALE", palette=palette)
    for reason in profile.rationale:
        console.print(
            Text.assemble(
                (f"  {g.bullet} ", palette.primary),
                (reason, palette.text_secondary),
            )
        )

    # Artifacts / next step footer
    console.print()
    if artifacts is not None:
        tfvars_path, report_path = artifacts
        console.print(
            Text.assemble(
                (f"  {g.check} ", palette.emerald),
                ("Written  ", palette.text_muted),
                (str(tfvars_path), palette.teal),
            )
        )
        console.print(
            Text.assemble(
                (f"  {g.check} ", palette.emerald),
                ("Written  ", palette.text_muted),
                (str(report_path), palette.teal),
            )
        )
        console.print(
            Text.assemble(
                (f"  {g.pointer} ", palette.primary),
                ("Stack    ", palette.text_muted),
                (profile.stack_path, palette.text_secondary),
            )
        )
    elif dry_run:
        whole_budget = plan.intent.budget_usd.to_integral_value(rounding="ROUND_CEILING")
        console.print(
            Text.assemble(
                (f"  {g.pointer} Dry-run complete (no files written). ", palette.text_muted),
                (
                    f"terrakit-iac plan --cloud {profile.cloud.value} "
                    f"--posture {profile.posture.value} "
                    f"--availability {profile.availability.value} "
                    f"--budget {whole_budget}",
                    palette.sky,
                ),
            )
        )
    console.print()


def render_veto_dashboard(
    console: Console,
    veto: VetoResult,
    *,
    version: str,
    theme_mode: ThemeMode = ThemeMode.DARK,
    dry_run: bool = False,
) -> None:
    """Render a calm, scannable Fail-Closed Constraint Veto report."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)
    profile = veto.requested_profile

    _print_header(
        console,
        palette=palette,
        version=version,
        catalog_version=veto.catalog_version,
        section="Policy Gate",
    )

    verdict_line = Text()
    verdict_line.append(f"{g.dot} ", style=f"bold {palette.crimson}")
    verdict_line.append("CONSTRAINT VETO", style=f"bold {palette.crimson}")
    verdict_line.append("  (exit 2)", style=palette.text_muted)
    verdict_line.append(f"   {g.bullet}   ", style=palette.border_strong)
    verdict_line.append(profile.cloud.value, style=f"bold {palette.sky}")
    verdict_line.append(
        f" / {profile.posture.value} / {profile.availability.value}",
        style=palette.text_primary,
    )

    metrics = Table.grid(expand=True, padding=(0, 3))
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)
    metrics.add_column(ratio=1)

    metrics.add_row(
        Text("Budget", style=palette.text_muted),
        Text("Required", style=palette.text_muted),
        Text("Shortfall", style=palette.text_muted),
        Text("Min Posture Floor", style=palette.text_muted),
    )
    metrics.add_row(
        Text(f"{_fmt_usd(veto.intent.budget_usd)}/mo", style=palette.text_primary),
        Text(f"{_fmt_usd(veto.minimum_required_budget_usd)}/mo", style=f"bold {palette.coral}"),
        Text(f"+{_fmt_usd(veto.budget_shortfall_usd)}/mo", style=f"bold {palette.crimson}"),
        Text(f"{_fmt_usd(veto.minimum_posture_budget_usd)}/mo", style=palette.violet),
    )

    card_table = Table.grid(expand=True)
    card_table.add_row(verdict_line)
    card_table.add_row(Text(veto.veto_reason, style=palette.text_secondary))
    card_table.add_row(Text(""))
    card_table.add_row(metrics)

    console.print(
        Padding(
            Panel(
                card_table,
                box=box.ROUNDED,
                border_style=palette.crimson,
                padding=(1, 2),
            ),
            (1, 2, 0, 2),
        )
    )

    console.print()
    _print_guardrails_line(console, profile.security_controls, palette=palette, locked=True)

    # Top cost drivers (compact, scannable)
    _print_section_label(console, "PRIMARY COST DRIVERS", palette=palette)
    drivers_table = Table(
        box=box.SIMPLE,
        border_style=palette.border,
        header_style=palette.text_muted,
        expand=True,
        padding=(0, 1),
    )
    drivers_table.add_column("Layer", style=palette.text_muted, no_wrap=True)
    drivers_table.add_column("Service & SKU", ratio=3)
    drivers_table.add_column("Share", justify="right", no_wrap=True)
    drivers_table.add_column("Monthly", justify="right", no_wrap=True)

    total_req = veto.minimum_required_budget_usd
    for rank, driver in enumerate(veto.cost_drivers):
        share_pct = (
            (driver.monthly_cost_usd / total_req * Decimal("100")).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
            if total_req > Decimal("0.00")
            else Decimal("0")
        )
        svc = Text()
        svc.append(driver.service, style=palette.text_primary)
        svc.append(f"  {g.bullet}  ", style=palette.border_strong)
        svc.append(driver.sku, style=palette.teal)

        cost_style = palette.coral if rank < 2 else palette.text_secondary
        drivers_table.add_row(
            driver.category.value,
            svc,
            Text(f"{share_pct}%", style=palette.text_muted),
            Text(_fmt_usd(driver.monthly_cost_usd), style=cost_style),
        )

    console.print(Padding(drivers_table, (0, 2, 0, 1)))

    # Closest valid trade-offs (clean numbered list, no claustrophobic grid borders)
    _print_section_label(console, "CLOSEST VALID TRADE-OFFS", palette=palette)
    for idx, opt in enumerate(veto.trade_offs, start=1):
        head = Text()
        head.append(f"  {idx}. ", style=f"bold {palette.primary}")
        head.append(
            f"{opt.cloud.value} / {opt.posture.value} / {opt.availability.value}",
            style=f"bold {palette.text_primary}",
        )
        head.append(
            f"   {_fmt_usd(opt.estimated_monthly_cost_usd)}/mo",
            style=f"bold {palette.teal}",
        )

        if opt.fits_current_budget:
            head.append("   fits budget", style=palette.emerald)
        else:
            head.append(f"   +{_fmt_usd(opt.budget_delta_usd)}/mo", style=palette.coral)

        if opt.preserves_security_posture:
            head.append(f"   {g.check} posture preserved", style=palette.emerald)
        else:
            head.append(f"   {g.warn} non-prod relaxation", style=palette.amber)

        console.print(head)
        console.print(Text(f"     {opt.summary}", style=palette.text_secondary))
        if opt.dropped_security_controls:
            dropped = ", ".join(opt.dropped_security_controls)
            console.print(Text(f"     Drops: {dropped}", style=palette.amber))
        console.print(
            Text.assemble(
                (f"     {g.pointer} ", palette.text_muted),
                (opt.cli_command, palette.sky),
            )
        )
        console.print()

    if not dry_run:
        console.print(
            Text(
                "  No terraform.tfvars.json was emitted (fail-closed posture gate).\n",
                style=palette.text_muted,
            )
        )


def render_catalog_matrix(
    console: Console,
    catalog: CloudCatalog,
    *,
    version: str,
    theme_mode: ThemeMode = ThemeMode.DARK,
    cloud_filter: CloudProvider | None = None,
    posture_filter: SecurityPosture | None = None,
    budget_usd: Decimal | None = None,
) -> None:
    """Render the 18-profile multi-cloud catalog cleanly with optional budget fit column."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)
    profiles = catalog.filter_profiles(cloud=cloud_filter, posture=posture_filter)

    _print_header(
        console,
        palette=palette,
        version=version,
        catalog_version=catalog.catalog_version,
        section=f"Catalog ({len(profiles)} profiles)",
    )

    table = Table(
        box=box.SIMPLE,
        border_style=palette.border,
        header_style=palette.text_muted,
        expand=True,
        padding=(0, 1),
    )
    table.add_column("Cloud", min_width=5, no_wrap=True)
    table.add_column("Posture", min_width=12)
    table.add_column("Tier", min_width=8, no_wrap=True)
    table.add_column("Region", style=palette.text_muted)
    table.add_column("Guardrails")
    table.add_column("Monthly", justify="right", min_width=7, no_wrap=True)
    if budget_usd is not None:
        table.add_column(f"vs {_fmt_usd(budget_usd)}", justify="right", min_width=10, no_wrap=True)

    for prof in profiles:
        ctrl = prof.security_controls
        posture_style = (
            palette.violet
            if prof.posture == SecurityPosture.ENTERPRISE_HARDENED
            else palette.text_secondary
        )
        guardrail_text = (
            Text("PE, WAF, KMS, OIDC", style=palette.violet)
            if (ctrl.enable_private_endpoints and ctrl.enable_waf and ctrl.enable_kms_cmk)
            else Text("OIDC, TLS", style=palette.text_muted)
        )

        row: list[RenderableType] = [
            Text(prof.cloud.value.upper(), style=f"bold {palette.sky}"),
            Text(prof.posture.value, style=posture_style),
            Text(prof.availability.value, style=palette.text_primary),
            prof.default_region,
            guardrail_text,
            Text(_fmt_usd(prof.total_monthly_cost_usd), style=palette.teal),
        ]

        if budget_usd is not None:
            if prof.total_monthly_cost_usd <= budget_usd:
                headroom = (budget_usd - prof.total_monthly_cost_usd).quantize(CENT)
                row.append(Text(f"{g.check} FITS (+{_fmt_usd(headroom)})", style=palette.emerald))
            else:
                over = (prof.total_monthly_cost_usd - budget_usd).quantize(CENT)
                row.append(Text(f"{g.cross} +{_fmt_usd(over)}", style=palette.crimson))

        table.add_row(*row)

    console.print(Padding(table, (0, 2, 1, 1)))


def render_init_skill_result(
    console: Console,
    *,
    version: str,
    target_file: Path,
    overwritten: bool,
    theme_mode: ThemeMode = ThemeMode.DARK,
) -> None:
    """Render concise confirmation after installing the portable SKILL.md."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)
    action = "Updated" if overwritten else "Installed"

    _print_header(
        console,
        palette=palette,
        version=version,
        section="Agent Skill",
    )
    console.print(
        Padding(
            Text.assemble(
                (f"{g.check} ", palette.emerald),
                (f"{action} portable SKILL.md ", palette.text_primary),
                (f"{g.arrow} ", palette.text_muted),
                (str(target_file), palette.teal),
            ),
            (1, 0, 1, 2),
        )
    )


def render_validation_results(
    console: Console,
    results: tuple[StackValidationResult, ...],
    *,
    version: str,
    theme_mode: ThemeMode = ThemeMode.DARK,
) -> None:
    """Render calm FinOps-story validation results across one or more IaC stacks."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)
    all_passed = all(res.passed for res in results)
    healthy = sum(1 for r in results if r.passed)

    _print_header(
        console,
        palette=palette,
        version=version,
        section=f"Blueprint Validation ({healthy}/{len(results)} healthy)",
    )

    status_line = Text()
    if all_passed:
        status_line.append(f"  {g.dot} VALIDATION PASSED", style=f"bold {palette.emerald}")
    else:
        status_line.append(f"  {g.dot} VALIDATION FAILED", style=f"bold {palette.crimson}")
    status_line.append(
        f"  ({healthy}/{len(results)} stacks healthy)",
        style=palette.text_muted,
    )
    console.print()
    console.print(status_line)

    table = Table(
        box=box.SIMPLE,
        border_style=palette.border,
        header_style=palette.text_muted,
        expand=True,
        padding=(0, 1),
    )
    table.add_column("Stack", style=palette.sky, ratio=2)
    table.add_column("Check", style=palette.text_muted, no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("Detail", style=palette.text_secondary, ratio=3)

    for res in results:
        parts = Path(res.stack_path).parts
        short_stack = "/".join(parts[-2:]) if len(parts) >= 2 else str(res.stack_path)
        for idx, chk in enumerate(res.checks):
            stack_label = short_stack if idx == 0 else ""
            if chk.status == CheckStatus.PASSED:
                st_text = Text(f"{g.check} pass", style=palette.emerald)
            elif chk.status == CheckStatus.SKIPPED:
                st_text = Text(f"{g.dash} skip", style=palette.amber)
            else:
                st_text = Text(f"{g.cross} fail", style=palette.crimson)
            table.add_row(stack_label, chk.name, st_text, chk.detail)

    console.print(Padding(table, (0, 2, 1, 1)))
