# Terrakit-IaC — Architecture & Product Specification (v1.0)

> **Tagline:** Constraint-Driven Multi-Cloud IaC Planner & Portable Agent Skill  
> **Target Repository:** `https://github.com/Harshil-kumar-4/terrakit-iac`  
> **PyPI & CLI Binary:** `terrakit-iac`  
> **Core Principle:** *AI gathers intent. Deterministic Python solves cost & posture constraints. OpenTofu/Terraform executes DRY blueprints.*

---

## 1. Problem Statement (Why Terrakit Exists)

In 2026, generating boilerplate `.tf` files is solved—any AI coding agent can scaffold HCL in seconds. The **real, unsolved Day-0 infrastructure pain points** are:

1. **Cost vs. Security Posture Trade-offs:** Teams either copy-paste bloated production modules into dev (burning budget on idle NAT gateways and Multi-AZ databases) or hack an insecure dev stack that leaks public endpoints and plaintext secrets into production.
2. **Multi-Cloud / Multi-Tier Variable Hell:** Switching between `azure`, `aws`, and `gcp`, or between `dev_lean` and `prod_ha`, forces engineers to manually edit dozens of `.tfvars` and drift away from organizational guardrails.
3. **Unsafe AI-Generated IaC:** Asking a coding agent to *"deploy this app to Azure/AWS"* produces inconsistent layouts, hallucinated SKUs, inaccurate cost estimates, and missing security controls.

---

## 2. Three-Layer Architecture

```text
User / Developer (or AI Coding Agent via SKILL.md)
        │
        ▼  Declares Intent: cloud, posture, budget_usd, availability, workload
┌──────────────────────────────────────────────────────────────┐
│  LAYER 3: Portable Agent Skill (skills/terrakit-iac/SKILL.md)│
│  Teaches Claude Code / Cursor / Antigravity / Copilot        │
│  to gather constraints & call `terrakit-iac` instead of      │
│  hallucinating HCL from scratch.                             │
└──────────────────────────┬───────────────────────────────────┘
                           │ invokes CLI
                           ▼
┌──────────────────────────────────────────────────────────┐
│  LAYER 1: Deterministic Planner Engine (Python CLI)      │
│  - Versioned Cloud Catalog (JSON: Azure, AWS, GCP SKUs)  │
│  - Fixed-point Decimal cost calculation (zero floats)    │
│  - Hard Constraint Solver & Security Posture Gate        │
│    (vetoes infeasible budget + enterprise_hardened)      │
│  - Emits: terraform.tfvars.json + DECISION_REPORT.md     │
└──────────────────────────┬───────────────────────────────┘
                           │ drives
                           ▼
┌──────────────────────────────────────────────────────────┐
│  LAYER 2: DRY Composable IaC Blueprints                  │
│  - OpenTofu / Terraform modules (networking, compute,    │
│    database, frontend, secrets_oidc, waf_observability)  │
│  - Terragrunt environment wrappers                       │
│  - Policy validation: `tofu validate` + `checkov`        │
└──────────────────────────────────────────────────────────┘
```

---

## 3. Core Functional Contract (v1 Scope)

### 3.1 Supported Intent Parameters
| Parameter | Values (v1) | Description |
| :--- | :--- | :--- |
| `--workload` | `three-tier-web` (default) | Frontend + Containerized API + Managed PostgreSQL |
| `--cloud` | `azure`, `aws`, `gcp` | Target cloud provider |
| `--posture` | `public_rapid`, `enterprise_hardened` | Security & network isolation contract |
| `--budget` | Positive integer (USD/mo) | Hard monthly estimated spend ceiling |
| `--availability` | `dev_lean`, `balanced`, `prod_ha` | Redundancy and uptime tier |

### 3.2 Hard Invariants (Non-Negotiable Engineering Rules)
1. **Zero LLM Math:** All monthly cost estimation uses Python `Decimal` from the versioned catalog (`catalog/hosting_profiles_v1.json`).
2. **Fail-Closed Security Posture:** If `--posture enterprise_hardened` requires Private Endpoints / Private VPC + WAF + KMS and the user's `--budget` is below the minimum viable SKU sum, Terrakit **MUST VETO** the plan (exit code `2`), never silently drop security controls, and return the **exact minimum viable budget** + **closest valid trade-offs**.
3. **Secretless by Default:** Every generated blueprint enforces OIDC / Managed Identity / Workload Identity Federation and native Secret Manager references—never plaintext credentials in `.tfvars`.
4. **Deterministic Output:** Running `terrakit-iac plan` with identical inputs and catalog version always produces byte-identical `terraform.tfvars.json` and `DECISION_REPORT.md`.

---

## 4. Proposed Repository Structure

```text
terrakit-iac/
├── README.md                         # Clear value prop, architecture diagram, quickstart
├── pyproject.toml                    # PyPI & CLI entrypoint: `terrakit-iac`
├── src/
│   └── terrakit/
│       ├── __init__.py
│       ├── cli.py                    # Typer CLI: interactive, plan, explain, catalog, validate, init-skill
│       ├── models.py                 # Pydantic models for Intent, Profile, PlanResult, Veto
│       ├── catalog.py                # Loader & schema validator for versioned cloud catalogs
│       ├── planner.py                # Deterministic Decimal constraint solver
│       ├── prompts.py                # Coding-agent style arrow-key interactive selector
│       ├── renderer.py               # Emits terraform.tfvars.json + DECISION_REPORT.md
│       ├── ui.py                     # Calm FinOps-story themed Rich terminal renderer
│       └── validator.py              # Stack structure, tfvars contract, OpenTofu/Terraform & Checkov validator
├── catalog/
│   └── hosting_profiles_v1.json      # Versioned Azure, AWS, GCP service tiers & pricing
├── blueprints/
│   └── three-tier-web/
│       ├── root.hcl                  # Terragrunt DRY root
│       ├── modules/                  # Cloud-specific minimal, clean OpenTofu/Terraform modules
│       │   ├── azure/
│       │   ├── aws/
│       │   └── gcp/
│       └── stacks/
│           ├── azure/{public_rapid,enterprise_hardened}/
│           ├── aws/{public_rapid,enterprise_hardened}/
│           └── gcp/{public_rapid,enterprise_hardened}/
├── skills/
│   └── terrakit-iac/
│       └── SKILL.md                  # Portable AI Agent Skill
├── tests/
│   ├── test_planner.py               # Feasible plans, budget vetoes, posture invariants
│   ├── test_catalog.py               # Catalog integrity & Decimal math checks
│   └── test_cli.py                   # End-to-end CLI & artifact generation tests
└── .github/
    └── workflows/
        └── ci.yml                    # pytest + ruff + mypy + tofu validate + checkov
```

---

## 5. CLI Commands & UX Contract (v1)

- `terrakit-iac` (no subcommand)
  - Displays a calm, low-glare Control Plane landing screen styled after the FinOps-story jewel-tone palette (`--theme dark|light`) with quick command navigation.
- `terrakit-iac interactive`
  - Coding-agent style guided session using arrow-key option selection (no typing enum names, no parenthesized inline sample defaults) and automatic artifact export into the default `plans/` directory.
- `terrakit-iac plan --cloud azure --posture enterprise_hardened --budget 550 --availability prod_ha`
  - Evaluates constraints, prints a calm FinOps-themed verdict summary (or raw `--json`), and writes byte-deterministic `terraform.tfvars.json` + `DECISION_REPORT.md` to the default `plans/` folder (overridable with `--out`), or exits `2` with a Constraint Veto breakdown + closest valid trade-offs and zero emitted `.tfvars`.
- `terrakit-iac explain --cloud aws --posture public_rapid --budget 150`
  - Dry-run architectural rationale and cost/posture evaluation without writing files.
- `terrakit-iac catalog [--cloud ...] [--posture ...] [--budget ...]`
  - Browses all 18 multi-cloud hosting profiles side by side with optional budget fit indicators.
- `terrakit-iac validate --stack blueprints/three-tier-web/stacks/azure/public_rapid`
  - Runs `tofu validate` / `terraform validate` (and `checkov` if installed) against the planned stack.
- `terrakit-iac init-skill --target .agents/skills/terrakit-iac`
  - Copies the portable `SKILL.md` into any developer repository so their AI coding agent can immediately use Terrakit-IaC.
