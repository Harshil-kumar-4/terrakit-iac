# Terrakit-IaC — Rapid 4-Iteration Sprint Plan (3–5 Days to Live v1)

> **Goal:** Ship a genuinely useful, tested, well-documented v1 (`terrakit-iac`) to `https://github.com/Harshil-kumar-4/terrakit-iac` and PyPI that backs up every single claim on your portfolio and resume.

---

## Iteration 1 — Core Deterministic Engine & Catalog (Day 1)
**Objective:** Build the Python package, versioned cloud catalog, and deterministic constraint solver with zero external cloud credentials required.

- [x] Initialize Python project (`pyproject.toml` with `typer`, `pydantic`, `rich`, `pytest`, `ruff`, `mypy`).
- [x] Author `catalog/hosting_profiles_v1.json` covering **Azure, AWS, and GCP** for the `three-tier-web` workload across `public_rapid` and `enterprise_hardened` postures and `dev_lean`, `balanced`, `prod_ha` availability tiers.
- [x] Implement `models.py`, `catalog.py`, and `planner.py` using Python `Decimal` exclusively for all cost math.
- [x] Implement hard **Constraint Veto** logic: when `budget < min_required_for_posture`, return a structured `VetoResult` with the minimum required budget and 2–3 actionable trade-offs.

**Exit Gate 1:** `pytest` passes 100% across all 18 (3 clouds × 2 postures × 3 availability) matrix combinations, including explicit tests proving `enterprise_hardened` + low budget ALWAYS vetoes and never silently downgrades security. *(Verified: 96 passed, ruff & strict mypy green.)*

---

## Iteration 2 — CLI UX & Artifact Generation (Day 2)
**Objective:** Make `terrakit` feel like a polished platform engineering tool developers enjoy running.

- [x] Implement `cli.py` (`terrakit interactive`, `terrakit plan`, `terrakit explain`, `terrakit catalog`, `terrakit init-skill`) with coding-agent style arrow-key selection, zero inline sample defaults, and default `plans/` artifact output.
- [x] Implement `renderer.py` to emit:
  - Byte-deterministic `terraform.tfvars.json`
  - Human-readable `DECISION_REPORT.md` (chosen SKUs, estimated monthly cost breakdown, enabled security guardrails, and rationale).
- [x] Add calm, low-glare FinOps-story themed Rich dashboards (`ui.py`, `--theme dark|light`) for `FEASIBLE` plans, `CONSTRAINT VETO` outputs, and catalog exploration.
- [x] Add `tests/test_renderer.py` and `tests/test_cli.py` verifying exit codes (`0` feasible, `2` vetoed), fail-closed file safety, interactive flows, and generated JSON/Markdown schemas.

**Exit Gate 2:** Running `terrakit plan --cloud azure --posture enterprise_hardened --budget 150` prints a clean veto summary with exit code `2` and emits no `.tfvars`; bumping `--budget 550` writes valid `terraform.tfvars.json` and `DECISION_REPORT.md` into `plans/` with exit code `0`. *(Verified: 109 passed, ruff & strict mypy green.)*

---

## Iteration 3 — DRY Multi-Cloud Blueprints & Validation (Day 3–4)
**Objective:** Wire real, clean OpenTofu/Terraform modules that consume Terrakit's emitted `terraform.tfvars.json`.

- [x] Create clean, minimal `blueprints/three-tier-web/` modules for **Azure**, **AWS**, and **GCP** (Networking, Compute, Database, Frontend, OIDC/Secrets, WAF/Observability) with posture flags (`enable_private_endpoints`, `enable_waf`, `enable_kms_cmk`, `high_availability`, `secretless_oidc`, `tls_enforced`).
- [x] Add DRY `root.hcl` and `terragrunt.hcl` wrappers for `public_rapid` and `enterprise_hardened` stacks consuming `plans/terraform.tfvars.json`.
- [x] Implement `validator.py` and `terrakit validate` to verify stack structure, `.tfvars` security contracts, `tofu validate` / `terraform validate`, and optional `checkov` scans.
- [x] Verify every stack passes `terraform init -backend=false && terraform validate` locally without needing live cloud credentials.

**Exit Gate 3:** All 6 stacks (`{azure,aws,gcp} × {public_rapid,enterprise_hardened}`) pass `terraform validate` / `tofu validate` cleanly against Terrakit-generated `terraform.tfvars.json`.

---

## Iteration 4 — Portable Agent Skill, CI & Launch Polish (Day 4–5)
**Objective:** Package the AI-native workflow, add GitHub Actions CI, and make the repository immediately impressive to any engineer or hiring manager.

- [x] Write `skills/terrakit-iac/SKILL.md` with clear trigger rules, constraint-interview protocol, CLI invocation steps, and safety rules (never bypass a Terrakit-IaC veto; never run `apply` without human approval).
- [x] Add `.github/workflows/ci.yml` running `ruff`, `mypy`, `pytest`, and `tofu validate` on every push/PR.
- [x] Write a crisp `README.md` with:
  - The 1-line thesis (*"Generating HCL is solved. Choosing safe multi-cloud topologies under real budgets isn't."*)
  - Architecture diagram (Mermaid)
  - 30-second Quickstart (both CLI and Agent Skill usage)
  - Example Feasible Plan output & Example Constraint Veto output.
- [x] Unify package, CLI command, and repository naming under `terrakit-iac` (`v0.1.1`) for clean PyPI & GitHub distribution.

**Exit Gate 4:** Green GitHub Actions badge on `main`, clean README, and working `terrakit-iac` CLI + `SKILL.md` installable in under 60 seconds.
