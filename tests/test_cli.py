"""End-to-end CLI tests covering Exit Gate 2, Rich dashboards, JSON output, and init-skill."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from terrakit.cli import app
from terrakit.renderer import DECISION_REPORT_FILENAME, TFVARS_FILENAME

runner = CliRunner()


def test_exit_gate_2_azure_hardened_150_vetoes_with_exit_2_and_writes_no_files(
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "vetoed_out"
    result = runner.invoke(
        app,
        [
            "plan",
            "--cloud",
            "azure",
            "--posture",
            "enterprise_hardened",
            "--budget",
            "150",
            "--out",
            str(out_dir),
        ],
    )

    assert result.exit_code == 2
    assert "CONSTRAINT VETO" in result.stdout
    assert "392.00" in result.stdout
    assert "Private Endpoints" in result.stdout
    assert not (out_dir / TFVARS_FILENAME).exists()
    assert not (out_dir / DECISION_REPORT_FILENAME).exists()


def test_exit_gate_2_azure_hardened_550_prod_ha_succeeds_and_writes_valid_artifacts(
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "feasible_out"
    result = runner.invoke(
        app,
        [
            "plan",
            "--cloud",
            "azure",
            "--posture",
            "enterprise_hardened",
            "--availability",
            "prod_ha",
            "--budget",
            "550",
            "--out",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0
    assert "FEASIBLE" in result.stdout
    assert "540.00" in result.stdout

    tfvars_path = out_dir / TFVARS_FILENAME
    report_path = out_dir / DECISION_REPORT_FILENAME
    assert tfvars_path.is_file()
    assert report_path.is_file()

    tfvars = json.loads(tfvars_path.read_text(encoding="utf-8"))
    assert tfvars["cloud"] == "azure"
    assert tfvars["security_posture"] == "enterprise_hardened"
    assert tfvars["availability_tier"] == "prod_ha"
    assert tfvars["enable_private_endpoints"] is True
    assert tfvars["enable_waf"] is True
    assert tfvars["enable_kms_cmk"] is True
    assert tfvars["terrakit_metadata"]["estimated_monthly_cost_usd"] == "540.00"

    report = report_path.read_text(encoding="utf-8")
    assert "GP_Standard_D2ds_v5_ZoneHA_Private" in report
    assert "AFD_Premium_HA_SWA" in report


def test_cli_plan_emits_byte_identical_artifacts_across_repeated_runs(tmp_path: Path) -> None:
    out_1 = tmp_path / "run_1"
    out_2 = tmp_path / "run_2"
    base_args = [
        "plan",
        "--cloud",
        "gcp",
        "--posture",
        "enterprise_hardened",
        "--availability",
        "balanced",
        "--budget",
        "400",
    ]
    res_1 = runner.invoke(app, [*base_args, "--out", str(out_1)])
    res_2 = runner.invoke(app, [*base_args, "--out", str(out_2)])

    assert res_1.exit_code == 0
    assert res_2.exit_code == 0
    assert (out_1 / TFVARS_FILENAME).read_bytes() == (out_2 / TFVARS_FILENAME).read_bytes()
    assert (out_1 / DECISION_REPORT_FILENAME).read_bytes() == (
        out_2 / DECISION_REPORT_FILENAME
    ).read_bytes()


def test_explain_dry_run_never_writes_files_for_feasible_or_vetoed(tmp_path: Path) -> None:
    feasible_res = runner.invoke(
        app,
        [
            "explain",
            "--cloud",
            "aws",
            "--posture",
            "public_rapid",
            "--budget",
            "150",
        ],
    )
    assert feasible_res.exit_code == 0
    assert "FEASIBLE" in feasible_res.stdout
    assert "Dry-run complete" in feasible_res.stdout

    veto_res = runner.invoke(
        app,
        [
            "explain",
            "--cloud",
            "aws",
            "--posture",
            "enterprise_hardened",
            "--budget",
            "100",
            "--theme",
            "light",
        ],
    )
    assert veto_res.exit_code == 2
    assert "CONSTRAINT VETO" in veto_res.stdout
    assert list(tmp_path.iterdir()) == []


def test_json_output_mode_preserves_exit_codes_and_machine_schema(tmp_path: Path) -> None:
    ok = runner.invoke(
        app,
        [
            "plan",
            "--cloud",
            "gcp",
            "--posture",
            "public_rapid",
            "--availability",
            "dev_lean",
            "--budget",
            "60",
            "--out",
            str(tmp_path / "json_ok"),
            "--json",
        ],
    )
    assert ok.exit_code == 0
    ok_payload = json.loads(ok.stdout)
    assert ok_payload["status"] == "FEASIBLE"
    assert ok_payload["estimated_monthly_cost_usd"] == "38.00"

    veto = runner.invoke(
        app,
        [
            "explain",
            "--cloud",
            "azure",
            "--posture",
            "enterprise_hardened",
            "--availability",
            "prod_ha",
            "--budget",
            "150",
            "--json",
        ],
    )
    assert veto.exit_code == 2
    veto_payload = json.loads(veto.stdout)
    assert veto_payload["status"] == "CONSTRAINT_VETO"
    assert veto_payload["minimum_required_budget_usd"] == "540.00"
    assert len(veto_payload["trade_offs"]) == 3


def test_home_navigator_version_and_catalog_commands() -> None:
    home = runner.invoke(app, [])
    assert home.exit_code == 0
    assert "terrakit-iac" in home.stdout
    assert "terrakit-iac interactive" in home.stdout

    ver = runner.invoke(app, ["--version"])
    assert ver.exit_code == 0
    assert "terrakit-iac" in ver.stdout
    assert "0.1.0" in ver.stdout

    cat = runner.invoke(app, ["catalog", "--cloud", "aws", "--budget", "200"])
    assert cat.exit_code == 0
    assert "AWS" in cat.stdout
    assert "FITS" in cat.stdout


def test_init_skill_copies_skill_md_and_respects_force(tmp_path: Path) -> None:
    target_dir = tmp_path / ".agents" / "skills" / "terrakit-iac"
    first = runner.invoke(app, ["init-skill", "--target", str(target_dir)])
    assert first.exit_code == 0
    skill_file = target_dir / "SKILL.md"
    assert skill_file.is_file()
    assert "Constraint-Driven Multi-Cloud IaC Planner" in skill_file.read_text(encoding="utf-8")

    duplicate = runner.invoke(app, ["init-skill", "--target", str(target_dir)])
    assert duplicate.exit_code == 1

    forced = runner.invoke(app, ["init-skill", "--target", str(target_dir), "--force"])
    assert forced.exit_code == 0
    assert "Updated" in forced.stdout


def test_interactive_selector_resolves_veto_without_sample_defaults_or_dir_prompt(
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "default_out"
    # Select by number/value: 2 (aws) -> 1 (enterprise_hardened) -> 3 (prod_ha) -> 300
    # -> Veto -> 2 (trade-off: aws/enterprise_hardened/balanced) -> 1 (write to default out_dir)
    simulated_input = "2\n1\n3\n300\n2\n1\n"
    res = runner.invoke(
        app,
        ["interactive", "--out", str(out_dir)],
        input=simulated_input,
    )

    assert res.exit_code == 0
    assert "CONSTRAINT VETO" in res.stdout
    assert "FEASIBLE" in res.stdout
    # Confirm noisy sample defaults & manual output directory prompt are absent
    assert "(azure)" not in res.stdout
    assert "(550)" not in res.stdout
    assert "Output directory" not in res.stdout
    assert (out_dir / TFVARS_FILENAME).is_file()
    assert (out_dir / DECISION_REPORT_FILENAME).is_file()
