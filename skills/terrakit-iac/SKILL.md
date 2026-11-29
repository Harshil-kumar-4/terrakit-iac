---
name: terrakit-iac
description: Constraint-driven multi-cloud IaC planner for Azure, AWS, and GCP. Use whenever the user asks to design, size, estimate, compare, or scaffold cloud infrastructure so deterministic Python solves Decimal cost and fail-closed security posture constraints instead of hallucinating HCL or SKUs.
---

# Terrakit-IaC — Constraint-Driven Multi-Cloud IaC Planner Skill

> **Core Principle:** *AI gathers intent. Deterministic Python (`terrakit-iac`) calculates exact `Decimal` costs & enforces security posture gates. OpenTofu/Terraform executes DRY blueprints.*

## 1. When to Activate This Skill
Activate this skill whenever the user wants to:
- Architect, size, estimate, or provision a web/API/database stack on **Azure**, **AWS**, or **GCP**.
- Compare multi-cloud monthly infrastructure costs or resilience tiers (`dev_lean`, `balanced`, `prod_ha`) under a budget ceiling.
- Generate safe, secretless OpenTofu / Terraform `.tfvars` or validate security posture (`enterprise_hardened` vs. `public_rapid`).

Do **not** write ad-hoc HCL from scratch or guess cloud SKU prices in your head when `terrakit-iac` supports the workload.

---

## 2. Constraint-Interview Protocol
Before running `terrakit-iac plan`, ensure you have these four intent parameters (ask concisely only for what is missing):

| Parameter | CLI Flag | Allowed Values (v1) | Notes |
| :--- | :--- | :--- | :--- |
| **Cloud Provider** | `--cloud` | `azure`, `aws`, `gcp` | Target cloud platform |
| **Security Posture** | `--posture` | `enterprise_hardened`, `public_rapid` | Default to `enterprise_hardened` for production or regulated data |
| **Availability Tier** | `--availability` | `dev_lean`, `balanced`, `prod_ha` | Redundancy & failover tier (`balanced` if unspecified) |
| **Monthly Budget** | `--budget` | Positive USD amount (e.g. `300`, `550`) | Hard monthly spend ceiling (730h on-demand baseline) |

Optional flags: `--workload three-tier-web`, `--region <cloud-region>`, `--env <name>`, `--out <dir>` (defaults to `plans/`).

---

## 3. Deterministic CLI Workflow

### Step A — Explore or Compare (Optional Dry-Run)
Inspect the 18-profile catalog or evaluate an intent without writing files:
```bash
terrakit-iac catalog --budget <usd>
terrakit-iac explain --cloud <cloud> --posture <posture> --availability <tier> --budget <usd> --json
```

### Step B — Solve Constraints & Emit Artifacts
Run the deterministic planner:
```bash
terrakit-iac plan --cloud <cloud> --posture <posture> --availability <tier> --budget <usd>
```

Handle the exit code strictly:
- **Exit Code `0` (`FEASIBLE`)**:
  - `terrakit-iac` wrote byte-deterministic `plans/terraform.tfvars.json` and `plans/DECISION_REPORT.md`.
  - Summarize the selected profile, exact monthly cost, remaining headroom, and active guardrails from `plans/DECISION_REPORT.md`.
- **Exit Code `2` (`CONSTRAINT_VETO`)**:
  - **STOP IMMEDIATELY.** `terrakit-iac` refused the plan because the budget cannot cover the requested posture/availability without dropping mandatory controls (`Private Endpoints`, `Managed WAF`, `Customer-Managed KMS`). No `.tfvars` file was written.
  - Report the exact `minimum_required_budget_usd`, `budget_shortfall_usd`, top cost drivers, and the 2–3 valid `trade_offs` returned by `terrakit-iac`.
  - Ask the user which trade-off they explicitly approve before re-running `terrakit-iac plan`.

### Step C — Validate Blueprints Against Generated Inputs
Verify the matching OpenTofu / Terraform stack and `.tfvars` contract:
```bash
terrakit-iac validate --stack blueprints/three-tier-web/stacks/<cloud>/<posture> --tfvars plans/terraform.tfvars.json
```

---

## 4. Non-Negotiable Safety Rules
1. **Never bypass a Constraint Veto (Exit Code `2`):** Never hand-edit `terraform.tfvars.json` to set `enable_private_endpoints = false`, `enable_waf = false`, or `enable_kms_cmk = false` on an `enterprise_hardened` stack, and never silently switch `--posture` to `public_rapid` without explicit user consent.
2. **Zero LLM Cost Math:** Always quote exact USD figures emitted by `terrakit-iac` (backed by Python `Decimal` and `catalog/hosting_profiles_v1.json`).
3. **Secretless by Default:** Never place passwords, API keys, client secrets, or static cloud credentials in `.tfvars`, HCL, or shell commands. All blueprints use GitHub OIDC / Managed Identity / Workload Identity Federation and IAM database authentication.
4. **Human-in-the-Loop Execution:** Running `terrakit-iac plan`, `terrakit-iac explain`, and `terrakit-iac validate` is safe and offline. **Never** run `tofu apply`, `terraform apply`, or `terragrunt apply` without explicit human approval after reviewing `plans/DECISION_REPORT.md`.
