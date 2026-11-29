"""Typer CLI entrypoint for Terrakit."""

from __future__ import annotations

import shutil
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError
from rich.rule import Rule
from rich.text import Text

from terrakit.catalog import CatalogValidationError, load_catalog
from terrakit.models import (
    AvailabilityTier,
    CloudProvider,
    FeasiblePlan,
    IntentRequest,
    SecurityPosture,
    VetoResult,
    WorkloadType,
)
from terrakit.planner import EXIT_CODE_FEASIBLE, EXIT_CODE_VETO, solve_plan
from terrakit.prompts import SelectOption, prompt_text_clean, select_option
from terrakit.renderer import write_plan_artifacts
from terrakit.ui import (
    ThemeMode,
    create_console,
    get_palette,
    glyphs_for,
    render_catalog_matrix,
    render_feasible_dashboard,
    render_home_screen,
    render_init_skill_result,
    render_validation_results,
    render_veto_dashboard,
)
from terrakit.validator import discover_all_stacks, validate_stack

CLI_VERSION = "0.1.1"
DEFAULT_PLANS_DIR = Path("plans")

app = typer.Typer(
    name="terrakit-iac",
    help=(
        "Constraint-Driven Multi-Cloud IaC Planner & Portable AI Agent Skill.\n\n"
        "AI gathers intent. Deterministic Python solves cost & posture constraints. "
        "OpenTofu/Terraform executes DRY blueprints."
    ),
    no_args_is_help=False,
    rich_markup_mode="rich",
    add_completion=False,
)


def _parse_budget_cli(raw_budget: str) -> Decimal:
    """Parse CLI --budget strictly into positive Decimal without float conversion."""
    cleaned = raw_budget.strip().lstrip("$")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise typer.BadParameter(
            f"Budget {raw_budget!r} is not a valid decimal USD amount."
        ) from exc
    if not amount.is_finite() or amount <= Decimal("0"):
        raise typer.BadParameter("Budget must be strictly greater than 0 USD/month.")
    return amount


def _resolve_bundled_skill_path() -> Path:
    package_dir = Path(__file__).resolve().parent
    repo_candidate = package_dir.parents[1] / "skills" / "terrakit-iac" / "SKILL.md"
    if repo_candidate.is_file():
        return repo_candidate

    bundled_candidate = package_dir / "_bundled_skills" / "terrakit-iac" / "SKILL.md"
    if bundled_candidate.is_file():
        return bundled_candidate

    raise FileNotFoundError(
        f"Bundled SKILL.md not found at {repo_candidate} or {bundled_candidate}."
    )


def _build_intent_or_exit(
    *,
    workload: WorkloadType,
    cloud: CloudProvider,
    posture: SecurityPosture,
    budget_raw: str,
    availability: AvailabilityTier,
    region: str | None,
    env_name: str,
    theme: ThemeMode,
) -> IntentRequest:
    budget_dec = _parse_budget_cli(budget_raw)
    try:
        return IntentRequest(
            workload=workload,
            cloud=cloud,
            posture=posture,
            budget_usd=budget_dec,
            availability=availability,
            region_override=region,
            environment_name=env_name,
        )
    except ValidationError as exc:
        err_console = create_console(theme, stderr=True)
        palette = get_palette(theme)
        err_console.print(Text(f"  Invalid intent: {exc}", style=palette.crimson))
        raise typer.Exit(code=1) from exc


@app.callback(invoke_without_command=True)
def main_callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", "-v", help="Show Terrakit version and exit."),
    ] = False,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Color theme from the FinOps-story palette (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Display the calm Terrakit landing navigator when invoked without a subcommand."""
    if version:
        console = create_console(theme)
        palette = get_palette(theme)
        console.print(
            Text.assemble(
                ("terrakit-iac ", f"bold {palette.primary}"),
                (f"v{CLI_VERSION}", palette.teal),
            )
        )
        raise typer.Exit(code=0)

    if ctx.invoked_subcommand is None:
        console = create_console(theme)
        catalog = load_catalog()
        render_home_screen(console, version=CLI_VERSION, catalog=catalog, theme_mode=theme)


@app.command("plan")
def plan_command(
    cloud: Annotated[
        CloudProvider,
        typer.Option("--cloud", "-c", help="Target cloud provider (azure, aws, gcp)."),
    ],
    posture: Annotated[
        SecurityPosture,
        typer.Option(
            "--posture",
            "-p",
            help="Security contract (public_rapid or enterprise_hardened).",
        ),
    ],
    budget: Annotated[
        str,
        typer.Option("--budget", "-b", help="Hard monthly spend ceiling in USD."),
    ],
    availability: Annotated[
        AvailabilityTier,
        typer.Option(
            "--availability",
            "-a",
            help="Resilience tier (dev_lean, balanced, prod_ha).",
        ),
    ] = AvailabilityTier.BALANCED,
    workload: Annotated[
        WorkloadType,
        typer.Option("--workload", "-w", help="Target workload archetype."),
    ] = WorkloadType.THREE_TIER_WEB,
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Output directory for generated plan artifacts."),
    ] = DEFAULT_PLANS_DIR,
    region: Annotated[
        str | None,
        typer.Option("--region", "-r", help="Optional cloud region override."),
    ] = None,
    env: Annotated[
        str,
        typer.Option("--env", "-e", help="Environment label written into tfvars metadata."),
    ] = "main",
    catalog_path: Annotated[
        Path | None,
        typer.Option("--catalog", help="Optional path to a custom versioned catalog JSON."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit raw deterministic JSON verdict to stdout."),
    ] = False,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Solve cloud cost & security constraints and write deterministic IaC artifacts."""
    intent = _build_intent_or_exit(
        workload=workload,
        cloud=cloud,
        posture=posture,
        budget_raw=budget,
        availability=availability,
        region=region,
        env_name=env,
        theme=theme,
    )

    try:
        catalog = load_catalog(catalog_path)
    except CatalogValidationError as exc:
        err_console = create_console(theme, stderr=True)
        err_console.print(f"[crimson]Catalog error:[/] {exc}")
        raise typer.Exit(code=1) from exc

    outcome = solve_plan(intent, catalog=catalog)
    console = create_console(theme)

    if isinstance(outcome, FeasiblePlan):
        artifacts = write_plan_artifacts(outcome, out)
        if json_output:
            typer.echo(outcome.model_dump_json(indent=2))
        else:
            render_feasible_dashboard(
                console,
                outcome,
                version=CLI_VERSION,
                theme_mode=theme,
                artifacts=artifacts,
                dry_run=False,
            )
        raise typer.Exit(code=EXIT_CODE_FEASIBLE)

    if json_output:
        typer.echo(outcome.model_dump_json(indent=2))
    else:
        render_veto_dashboard(
            console,
            outcome,
            version=CLI_VERSION,
            theme_mode=theme,
            dry_run=False,
        )
    raise typer.Exit(code=EXIT_CODE_VETO)


@app.command("explain")
def explain_command(
    cloud: Annotated[
        CloudProvider,
        typer.Option("--cloud", "-c", help="Target cloud provider (azure, aws, gcp)."),
    ],
    posture: Annotated[
        SecurityPosture,
        typer.Option(
            "--posture",
            "-p",
            help="Security contract (public_rapid or enterprise_hardened).",
        ),
    ],
    budget: Annotated[
        str,
        typer.Option("--budget", "-b", help="Hard monthly spend ceiling in USD."),
    ],
    availability: Annotated[
        AvailabilityTier,
        typer.Option(
            "--availability",
            "-a",
            help="Resilience tier (dev_lean, balanced, prod_ha).",
        ),
    ] = AvailabilityTier.BALANCED,
    workload: Annotated[
        WorkloadType,
        typer.Option("--workload", "-w", help="Target workload archetype."),
    ] = WorkloadType.THREE_TIER_WEB,
    region: Annotated[
        str | None,
        typer.Option("--region", "-r", help="Optional cloud region override."),
    ] = None,
    catalog_path: Annotated[
        Path | None,
        typer.Option("--catalog", help="Optional path to a custom versioned catalog JSON."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit raw deterministic JSON verdict to stdout."),
    ] = False,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Dry-run architectural rationale and constraint evaluation without writing files."""
    intent = _build_intent_or_exit(
        workload=workload,
        cloud=cloud,
        posture=posture,
        budget_raw=budget,
        availability=availability,
        region=region,
        env_name="dry-run",
        theme=theme,
    )

    try:
        catalog = load_catalog(catalog_path)
    except CatalogValidationError as exc:
        err_console = create_console(theme, stderr=True)
        err_console.print(f"[crimson]Catalog error:[/] {exc}")
        raise typer.Exit(code=1) from exc

    outcome = solve_plan(intent, catalog=catalog)
    console = create_console(theme)

    if isinstance(outcome, FeasiblePlan):
        if json_output:
            typer.echo(outcome.model_dump_json(indent=2))
        else:
            render_feasible_dashboard(
                console,
                outcome,
                version=CLI_VERSION,
                theme_mode=theme,
                artifacts=None,
                dry_run=True,
            )
        raise typer.Exit(code=EXIT_CODE_FEASIBLE)

    if json_output:
        typer.echo(outcome.model_dump_json(indent=2))
    else:
        render_veto_dashboard(
            console,
            outcome,
            version=CLI_VERSION,
            theme_mode=theme,
            dry_run=True,
        )
    raise typer.Exit(code=EXIT_CODE_VETO)


@app.command("catalog")
def catalog_command(
    cloud: Annotated[
        CloudProvider | None,
        typer.Option("--cloud", "-c", help="Filter matrix by cloud provider."),
    ] = None,
    posture: Annotated[
        SecurityPosture | None,
        typer.Option("--posture", "-p", help="Filter matrix by security posture."),
    ] = None,
    budget: Annotated[
        str | None,
        typer.Option("--budget", "-b", help="Highlight profiles fitting a monthly USD ceiling."),
    ] = None,
    catalog_path: Annotated[
        Path | None,
        typer.Option("--catalog", help="Optional path to a custom versioned catalog JSON."),
    ] = None,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Browse the versioned 18-profile multi-cloud catalog matrix."""
    budget_dec = _parse_budget_cli(budget) if budget is not None else None
    try:
        catalog = load_catalog(catalog_path)
    except CatalogValidationError as exc:
        err_console = create_console(theme, stderr=True)
        err_console.print(f"[crimson]Catalog error:[/] {exc}")
        raise typer.Exit(code=1) from exc

    console = create_console(theme)
    render_catalog_matrix(
        console,
        catalog,
        version=CLI_VERSION,
        theme_mode=theme,
        cloud_filter=cloud,
        posture_filter=posture,
        budget_usd=budget_dec,
    )


@app.command("interactive")
def interactive_command(
    out: Annotated[
        Path,
        typer.Option(
            "--out",
            "-o",
            help="Default directory for generated plan artifacts.",
        ),
    ] = DEFAULT_PLANS_DIR,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Launch the coding-agent style interactive Terrakit planner."""
    console = create_console(theme)
    palette = get_palette(theme)
    g = glyphs_for(console)
    catalog = load_catalog()

    console.print()
    console.print(
        Text.assemble(
            (f"  {g.diamond} ", palette.primary),
            ("terrakit-iac", f"bold {palette.text_primary}"),
            (f"  {g.bullet}  ", palette.border_strong),
            ("interactive session", palette.text_muted),
        )
    )
    console.print(Rule(style=palette.border))
    console.print()

    try:
        cloud_choice = select_option(
            console,
            "Target cloud provider",
            [
                SelectOption("azure", "Azure", "Container Apps + PostgreSQL Flexible + Front Door"),
                SelectOption("aws", "AWS", "App Runner / ECS Fargate + RDS + CloudFront"),
                SelectOption("gcp", "GCP", "Cloud Run v2 + Cloud SQL + Cloud CDN"),
            ],
            theme_mode=theme,
            step_label="1/4",
        )
        posture_choice = select_option(
            console,
            "Security posture",
            [
                SelectOption(
                    "enterprise_hardened",
                    "enterprise_hardened",
                    "Private Endpoints, Managed WAF, KMS CMK, Secretless OIDC",
                ),
                SelectOption(
                    "public_rapid",
                    "public_rapid",
                    "Fast iteration with Secretless OIDC and TLS enforced",
                ),
            ],
            theme_mode=theme,
            step_label="2/4",
        )
        avail_choice = select_option(
            console,
            "Availability tier",
            [
                SelectOption("dev_lean", "dev_lean", "Lowest burn, Single-AZ, minimal replicas"),
                SelectOption("balanced", "balanced", "Always-warm API, Single-AZ database"),
                SelectOption(
                    "prod_ha",
                    "prod_ha",
                    "Multi-AZ / Regional HA with synchronous standby",
                ),
            ],
            theme_mode=theme,
            step_label="3/4",
        )

        budget_dec: Decimal | None = None
        while budget_dec is None:
            raw_budget = prompt_text_clean(
                console,
                "Monthly budget ceiling",
                suffix="USD/mo",
                theme_mode=theme,
                step_label="4/4",
            )
            try:
                budget_dec = _parse_budget_cli(raw_budget)
            except typer.BadParameter as exc:
                console.print(Text(f"    {exc}", style=palette.crimson))

        console.print(
            Text.assemble(
                (f"  {g.check} ", palette.emerald),
                ("Monthly budget ceiling  ", palette.text_muted),
                (f"${budget_dec.quantize(Decimal('0.01')):.2f}/mo", f"bold {palette.text_primary}"),
            )
        )

        intent = IntentRequest(
            workload=WorkloadType.THREE_TIER_WEB,
            cloud=CloudProvider(cloud_choice),
            posture=SecurityPosture(posture_choice),
            budget_usd=budget_dec,
            availability=AvailabilityTier(avail_choice),
            environment_name="main",
        )
        outcome: FeasiblePlan | VetoResult = solve_plan(intent, catalog=catalog)

        if isinstance(outcome, VetoResult):
            render_veto_dashboard(
                console,
                outcome,
                version=CLI_VERSION,
                theme_mode=theme,
                dry_run=True,
            )
            tradeoff_choices = [
                SelectOption(
                    str(idx),
                    f"{opt.cloud.value} / {opt.posture.value} / {opt.availability.value}",
                    f"${opt.estimated_monthly_cost_usd:.2f}/mo"
                    + (" · posture preserved" if opt.preserves_security_posture else " · non-prod"),
                )
                for idx, opt in enumerate(outcome.trade_offs, start=1)
            ]
            tradeoff_choices.append(
                SelectOption("quit", "Keep veto and exit", "No artifacts will be written")
            )
            pick = select_option(
                console,
                "Next action",
                tradeoff_choices,
                theme_mode=theme,
            )
            if pick == "quit":
                raise typer.Exit(code=EXIT_CODE_VETO)

            chosen = outcome.trade_offs[int(pick) - 1]
            next_budget = (
                intent.budget_usd
                if chosen.fits_current_budget
                else chosen.estimated_monthly_cost_usd
            )
            resolved_intent = IntentRequest(
                workload=intent.workload,
                cloud=chosen.cloud,
                posture=chosen.posture,
                availability=chosen.availability,
                budget_usd=next_budget,
                environment_name=intent.environment_name,
            )
            outcome = solve_plan(resolved_intent, catalog=catalog)

        if isinstance(outcome, FeasiblePlan):
            next_step = select_option(
                console,
                "Artifacts",
                [
                    SelectOption(
                        "write",
                        f"Write to ./{out.as_posix()}",
                        "terraform.tfvars.json + DECISION_REPORT.md",
                    ),
                    SelectOption("skip", "Skip writing files", "Display plan summary only"),
                ],
                theme_mode=theme,
            )
            artifacts: tuple[Path, Path] | None = None
            if next_step == "write":
                artifacts = write_plan_artifacts(outcome, out)

            render_feasible_dashboard(
                console,
                outcome,
                version=CLI_VERSION,
                theme_mode=theme,
                artifacts=artifacts,
                dry_run=(next_step != "write"),
            )
            raise typer.Exit(code=EXIT_CODE_FEASIBLE)
    except (KeyboardInterrupt, EOFError):
        console.print(Text("\n  Session cancelled.\n", style=palette.text_muted))
        raise typer.Exit(code=130) from None

    raise typer.Exit(code=EXIT_CODE_VETO)


@app.command("init-skill")
def init_skill_command(
    target: Annotated[
        Path,
        typer.Option(
            "--target",
            "-t",
            help="Target directory where SKILL.md will be installed.",
        ),
    ] = Path(".agents/skills/terrakit-iac"),
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Overwrite an existing SKILL.md if present."),
    ] = False,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Copy the portable Terrakit SKILL.md into any developer repository."""
    try:
        source_skill = _resolve_bundled_skill_path()
    except FileNotFoundError as exc:
        err_console = create_console(theme, stderr=True)
        err_console.print(f"[crimson]Skill installation failed:[/] {exc}")
        raise typer.Exit(code=1) from exc

    target.mkdir(parents=True, exist_ok=True)
    destination = target / "SKILL.md"
    existed = destination.exists()
    if existed and not force:
        err_console = create_console(theme, stderr=True)
        palette = get_palette(theme)
        err_console.print(
            Text(
                f"  {destination} already exists. Re-run with --force to overwrite.",
                style=palette.amber,
            )
        )
        raise typer.Exit(code=1)

    shutil.copyfile(source_skill, destination)
    console = create_console(theme)
    render_init_skill_result(
        console,
        version=CLI_VERSION,
        target_file=destination,
        overwritten=existed,
        theme_mode=theme,
    )


@app.command("validate")
def validate_command(
    stack: Annotated[
        Path | None,
        typer.Option(
            "--stack",
            "-s",
            help="Path to a blueprint stack (omit or pass --all to validate all 6 stacks).",
        ),
    ] = None,
    all_stacks: Annotated[
        bool,
        typer.Option(
            "--all",
            help="Validate all 6 three-tier-web cloud/posture stacks.",
        ),
    ] = False,
    tfvars: Annotated[
        Path | None,
        typer.Option(
            "--tfvars",
            help="Optional terraform.tfvars.json to verify against the stack contract.",
        ),
    ] = None,
    checkov: Annotated[
        bool,
        typer.Option("--checkov", help="Run optional Checkov policy scan if installed."),
    ] = False,
    strict_tools: Annotated[
        bool,
        typer.Option(
            "--strict-tools",
            help="Fail if neither tofu nor terraform is installed.",
        ),
    ] = False,
    skip_iac_cli: Annotated[
        bool,
        typer.Option(
            "--skip-iac-cli",
            help="Run only structural & tfvars contract checks without invoking tofu/terraform.",
        ),
    ] = False,
    reinit: Annotated[
        bool,
        typer.Option("--reinit", help="Force tofu/terraform init -backend=false before validate."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit machine-readable JSON validation output."),
    ] = False,
    theme: Annotated[
        ThemeMode,
        typer.Option("--theme", help="Terminal theme mode (dark or light)."),
    ] = ThemeMode.DARK,
) -> None:
    """Validate OpenTofu/Terraform blueprint stacks and tfvars security contracts."""
    if stack is not None and not all_stacks:
        targets: tuple[Path, ...] = (stack,)
    else:
        targets = discover_all_stacks()

    if tfvars is not None and len(targets) > 1:
        err_console = create_console(theme, stderr=True)
        err_console.print(
            "[crimson]Specify --stack when passing an explicit --tfvars file.[/]"
        )
        raise typer.Exit(code=1)

    results = tuple(
        validate_stack(
            target_dir,
            tfvars_path=tfvars if len(targets) == 1 else None,
            run_checkov=checkov,
            require_iac_cli=strict_tools,
            skip_iac_cli=skip_iac_cli,
            reinit=reinit,
        )
        for target_dir in targets
    )

    if json_output:
        import json as _json

        typer.echo(_json.dumps([r.to_dict() for r in results], indent=2))
    else:
        console = create_console(theme)
        render_validation_results(
            console,
            results,
            version=CLI_VERSION,
            theme_mode=theme,
        )

    if not all(r.passed for r in results):
        raise typer.Exit(code=1)
