# Terrakit

> **Generating HCL is solved. Choosing safe multi-cloud topologies under real budgets isn't.**

[![CI](https://github.com/Harshil-kumar-4/terrakit/actions/workflows/ci.yml/badge.svg)](https://github.com/Harshil-kumar-4/terrakit/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3645F5.svg)](https://www.python.org/)
[![IaC](https://img.shields.io/badge/IaC-OpenTofu%20%7C%20Terraform%20%7C%20Terragrunt-0D9488.svg)](./blueprints/three-tier-web)
[![License: MIT](https://img.shields.io/badge/license-MIT-16A34A.svg)](./LICENSE)

**Terrakit** is a **Constraint-Driven Multi-Cloud IaC Planner & Portable AI Agent Skill** for **Azure**, **AWS**, and **GCP**.

Instead of letting developers or AI coding agents hallucinate cloud SKUs, guess monthly bills with floating-point math, or silently strip security controls to fit a budget, Terrakit separates responsibilities cleanly:

- **AI (or Interactive CLI) gathers intent** (`cloud`, `posture`, `availability`, `budget`).
- **Deterministic Python solves cost & security constraints** using exact fixed-point `Decimal` arithmetic over a versioned 18-profile cloud catalog.
- **Hard policy gates decide** — vetoing infeasible `enterprise_hardened` plans (exit code `2`) rather than silently dropping Private Endpoints, Managed WAF, or Customer-Managed KMS keys.
- **DRY OpenTofu / Terraform & Terragrunt blueprints execute** byte-deterministic `plans/terraform.tfvars.json` inputs with secretless OIDC / Managed Identity by default.

---

## Architecture

```mermaid
flowchart TD
    User["Developer / Platform Engineer"] -->|"Interactive CLI or Flags"| CLI["Layer 1 · Deterministic Planner CLI (Python)"]
    Agent["AI Coding Agent (Claude Code / Cursor / Antigravity / Copilot)"] -->|"Reads skills/terrakit/SKILL.md"| CLI

    subgraph Layer1["Layer 1 · Deterministic Constraint Solver"]
        Catalog["Versioned Cloud Catalog\ncatalog/hosting_profiles_v1.json\n(18 Azure / AWS / GCP Profiles)"] --> CLI
        CLI --> Gate{"Budget >= Posture Floor?"}
        Gate -->|"No (Fail-Closed Exit 2)"| Veto["Constraint Veto Report\nExact Shortfall + Cost Drivers +\n2-3 Valid Trade-Offs (Zero Files Written)"]
        Gate -->|"Yes (Exit 0)"| Artifacts["Byte-Deterministic Plan Bundle\nplans/terraform.tfvars.json\nplans/DECISION_REPORT.md"]
    end

    subgraph Layer2["Layer 2 · DRY Secretless IaC Blueprints"]
        Artifacts --> Stacks["6 Posture-Gated Stacks\n{azure, aws, gcp} × {public_rapid, enterprise_hardened}\n+ Terragrunt root.hcl"]
        Stacks --> Modules["Cloud Modules\nNetworking · Compute · PostgreSQL 16 · Edge CDN/WAF · KMS & OIDC"]
        Stacks --> Validate["terrakit validate\nContract Check + tofu/terraform validate + Checkov"]
    end
```

---

## Core Engineering Guarantees

1. **Zero Float / Zero LLM Math:** Every component and profile total in `catalog/hosting_profiles_v1.json` is stored as an exact decimal string and summed with Python `Decimal`. Unquoted JSON floats and Python `float` inputs are rejected at validation time.
2. **Fail-Closed Security Posture:** Requesting `--posture enterprise_hardened` under an insufficient `--budget` **always exits `2`**, explains the exact dollar shortfall, locks Private Endpoints + WAF + KMS CMK, and presents the closest valid trade-offs. Even at the HCL layer, `enterprise_hardened` stacks enforce `validation {}` blocks that reject tampered `.tfvars`.
3. **Secretless by Default:** Zero static passwords or access keys in `.tfvars` or HCL. Blueprints wire GitHub Actions OIDC, Azure Managed Identity + Entra PostgreSQL auth, AWS IAM Roles + RDS Secrets Manager master secret + IAM DB Auth, and GCP Workload Identity Federation + Cloud SQL IAM Auth.
4. **Byte-Deterministic Artifacts:** Identical intent + catalog version always emit byte-identical LF-normalized `plans/terraform.tfvars.json` and `plans/DECISION_REPORT.md`.

---

## 30-Second Quickstart

### 1. Install Globally as a CLI Tool (`terrakit`)

**Ubuntu / Linux / macOS:**
```bash
# From PyPI (once published)
uv tool install terrakit-iac
# Or directly from GitHub right now
uv tool install git+https://github.com/Harshil-kumar-4/terrakit.git
```

**Windows (PowerShell):**
```powershell
# From PyPI (once published)
uv tool install terrakit-iac --link-mode copy
# Or directly from GitHub right now
uv tool install git+https://github.com/Harshil-kumar-4/terrakit.git --link-mode copy
```

*(For local contributor setup: `git clone https://github.com/Harshil-kumar-4/terrakit.git && cd terrakit && uv sync`)*

### 2. Guided Interactive Session (Arrow-Key Navigation)
```bash
terrakit interactive
```
Use `↑`/`↓` and `Enter` to choose cloud, posture, and availability, enter a monthly USD ceiling, navigate live trade-offs if vetoed, and write `plans/terraform.tfvars.json` + `plans/DECISION_REPORT.md`.

### 3. Non-Interactive CLI Commands
```bash
# Browse all 18 Azure, AWS, and GCP profiles against a $350/mo ceiling
uv run terrakit catalog --budget 350

# Dry-run rationale check (writes zero files)
uv run terrakit explain --cloud aws --posture public_rapid --budget 150

# Generate deterministic IaC artifacts into ./plans/
uv run terrakit plan \
  --cloud azure \
  --posture enterprise_hardened \
  --availability prod_ha \
  --budget 550

# Validate blueprint stacks & generated tfvars contract with OpenTofu / Terraform
uv run terrakit validate \
  --stack blueprints/three-tier-web/stacks/azure/enterprise_hardened \
  --tfvars plans/terraform.tfvars.json
```

### 4. Install Portable AI Agent Skill Into Any Repo
Teach Claude Code, Cursor, Antigravity, or GitHub Copilot to gather constraints and invoke `terrakit` instead of hallucinating HCL:
```bash
uv run terrakit init-skill --target .agents/skills/terrakit
```

---

## Example CLI Verdicts

### Example 1 — `FEASIBLE` Plan (Exit Code `0`)
```text
$ terrakit plan --cloud azure --posture enterprise_hardened --availability prod_ha --budget 550

  ◆ terrakit v0.1.0  ·  catalog v1.0.0  ·  Plan
───────────────────────────────────────────────────────────────────────────────

  ┌─────────────────────────────────────────────────────────────────────────┐
  │  ● FEASIBLE  (exit 0)   ·   azure / enterprise_hardened / prod_ha       │
  │  Regulated production Azure topology with Zone-Redundant HA PostgreSQL, │
  │  Private Link, Front Door Premium WAF, and HSM CMK.                     │
  │                                                                         │
  │  Estimated         Budget           Headroom         Resilience         │
  │  $540.00/mo        $550.00/mo       +$10.00/mo       Multi-AZ HA,       │
  │                                                      3-16x, 35d PITR    │
  │  Budget used  ━━━━━━━━━━━━━━━━━━━━━━━━  98.2%                           │
  └─────────────────────────────────────────────────────────────────────────┘

  Guardrails          ✓ Private Endpoints   ✓ WAF   ✓ KMS CMK   ✓ Secretless OIDC   ✓ TLS

  ✓ Written  plans/terraform.tfvars.json
  ✓ Written  plans/DECISION_REPORT.md
  ▸ Stack    blueprints/three-tier-web/stacks/azure/enterprise_hardened
```

### Example 2 — Fail-Closed `CONSTRAINT VETO` (Exit Code `2`)
```text
$ terrakit plan --cloud aws --posture enterprise_hardened --availability prod_ha --budget 300

  ◆ terrakit v0.1.0  ·  catalog v1.0.0  ·  Policy Gate
───────────────────────────────────────────────────────────────────────────────

  ┌─────────────────────────────────────────────────────────────────────────┐
  │  ● CONSTRAINT VETO  (exit 2)   ·   aws / enterprise_hardened / prod_ha  │
  │  Hard Constraint Veto: aws/enterprise_hardened/prod_ha requires         │
  │  $528.00/mo (budget: $300.00/mo; shortfall: $228.00/mo). Terrakit       │
  │  refuses to silently drop Private Endpoints, Managed WAF, or            │
  │  Customer-Managed KMS keys. The minimum viable enterprise_hardened      │
  │  budget on aws (dev_lean) is $186.00/mo.                                │
  │                                                                         │
  │  Budget            Required         Shortfall        Min Posture Floor  │
  │  $300.00/mo        $528.00/mo       +$228.00/mo      $186.00/mo         │
  └─────────────────────────────────────────────────────────────────────────┘

  Protected controls  ✓ Private Endpoints   ✓ WAF   ✓ KMS CMK   ✓ Secretless OIDC   ✓ TLS

  CLOSEST VALID TRADE-OFFS
  1. aws / enterprise_hardened / prod_ha   $528.00/mo   +$228.00/mo   ✓ posture preserved
     ▸ terrakit plan --cloud aws --posture enterprise_hardened --availability prod_ha --budget 528
  2. aws / enterprise_hardened / dev_lean   $186.00/mo   fits budget   ✓ posture preserved
     ▸ terrakit plan --cloud aws --posture enterprise_hardened --availability dev_lean --budget 300
  3. aws / public_rapid / balanced   $142.00/mo   fits budget   ! non-prod relaxation
     Drops: private_endpoints, waf, kms_cmk
     ▸ terrakit plan --cloud aws --posture public_rapid --availability balanced --budget 300

  No terraform.tfvars.json was emitted (fail-closed posture gate).
```

---

## Multi-Cloud Catalog Matrix (`v1.0.0` · `three-tier-web`)

All prices represent deterministic 730-hour monthly baselines across 6 managed layers (`networking`, `compute`, `database`, `frontend`, `secrets_oidc`, `waf_observability`):

| Cloud | Default Region | Posture | `dev_lean` | `balanced` | `prod_ha` | Mandatory Security Guardrails |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| **Azure** | `eastus2` | `public_rapid` | `$42.50` | `$134.00` | `$412.00` | Managed Identity, GitHub OIDC, TLS 1.3 |
| **Azure** | `eastus2` | `enterprise_hardened` | `$276.00` | `$392.00` | `$540.00` | + Private Link, Front Door Premium WAF, Key Vault HSM CMK |
| **AWS** | `us-east-1` | `public_rapid` | `$45.00` | `$142.00` | `$360.00` | IAM OIDC, CloudFront OAC, RDS IAM Auth, TLS |
| **AWS** | `us-east-1` | `enterprise_hardened` | `$186.00` | `$312.00` | `$528.00` | + PrivateLink VPC Endpoints, WAFv2 OWASP, KMS CMK |
| **GCP** | `us-central1` | `public_rapid` | `$38.00` | `$139.00` | `$372.00` | Workload Identity Federation, Cloud SQL IAM Auth, TLS |
| **GCP** | `us-central1` | `enterprise_hardened` | `$196.00` | `$320.00` | `$513.00` | + Private Service Connect, Cloud Armor WAF, Cloud KMS CMEK |

---

## Repository Structure

```text
terrakit/
├── catalog/
│   └── hosting_profiles_v1.json      # Versioned 18-profile Azure, AWS & GCP SKU/cost catalog
├── src/terrakit/
│   ├── models.py                     # Strict Pydantic models & float-rejecting Decimal types
│   ├── catalog.py                    # Catalog loader, JSON float blocker & monotonicity checks
│   ├── planner.py                    # Deterministic constraint solver & trade-off engine
│   ├── renderer.py                   # Byte-deterministic tfvars.json & DECISION_REPORT.md writer
│   ├── validator.py                  # Blueprint, tfvars contract, OpenTofu/Terraform & Checkov validator
│   ├── prompts.py                    # Coding-agent style arrow-key interactive selector
│   ├── ui.py                         # Calm FinOps-story themed Rich terminal views (--theme dark|light)
│   └── cli.py                        # Typer CLI: interactive, plan, explain, catalog, validate, init-skill
├── blueprints/three-tier-web/
│   ├── root.hcl                      # DRY Terragrunt root consuming plans/terraform.tfvars.json
│   ├── modules/{azure,aws,gcp}/      # Secretless cloud modules across all 6 architecture layers
│   └── stacks/{azure,aws,gcp}/       # 6 posture-gated stacks (public_rapid & enterprise_hardened)
├── skills/terrakit/
│   └── SKILL.md                      # Portable AI Agent Skill
├── docs/                             # Architecture PRD & Sprint Plan
└── tests/                            # 119+ pytest tests across catalog, planner, renderer, CLI & blueprints
```

---

## Local Development & Verification

```bash
uv run ruff check src tests
uv run mypy src tests
uv run pytest -v
uv run terrakit validate --all --strict-tools
```

## License

MIT © [Harshil Kumar](https://github.com/Harshil-kumar-4)
