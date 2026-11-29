# Terrakit-IaC (`terrakit-iac`)

> **Generating HCL is solved. Choosing safe multi-cloud topologies under real budgets isn't.**

[![CI](https://github.com/Harshil-kumar-4/terrakit-iac/actions/workflows/ci.yml/badge.svg)](https://github.com/Harshil-kumar-4/terrakit-iac/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/terrakit-iac?color=6370FF&label=pypi%20%7C%20terrakit-iac)](https://pypi.org/project/terrakit-iac/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3645F5.svg)](https://www.python.org/)
[![IaC](https://img.shields.io/badge/IaC-OpenTofu%20%7C%20Terraform%20%7C%20Terragrunt-0D9488.svg)](./blueprints/three-tier-web)
[![License: MIT](https://img.shields.io/badge/license-MIT-16A34A.svg)](./LICENSE)

**Terrakit-IaC** (`terrakit-iac`) is a **Constraint-Driven Multi-Cloud Infrastructure-as-Code Planner & Portable AI Agent Skill** for **Azure**, **AWS**, and **GCP**.

Instead of letting developers or AI coding agents hallucinate cloud SKUs, guess monthly bills with floating-point math, or silently strip security controls to fit a budget, `terrakit-iac` enforces a strict 3-layer separation:

1. **Intent Layer (Interactive CLI or AI Agent Skill):** Collects 4 crisp constraints — `cloud`, `posture`, `availability`, and monthly `budget`.
2. **Deterministic Solver Engine (Python `Decimal`):** Computes exact 730-hour monthly costs across a versioned 18-profile cloud catalog and enforces a **fail-closed Security Posture Gate** — vetoing infeasible `enterprise_hardened` plans (exit code `2`) rather than silently dropping Private Endpoints, Managed WAF, or Customer-Managed KMS keys.
3. **Composable IaC Blueprints (OpenTofu / Terraform & Terragrunt):** Consumes byte-deterministic `plans/terraform.tfvars.json` inputs with **secretless OIDC / Managed Identity** enforced end-to-end.

> **Naming Note:** `terrakit-iac` is a Cloud Infrastructure-as-Code & FinOps planner (`Harshil-kumar-4/terrakit-iac`) and is unrelated to IBM's `terrakit` geospatial ML dataset library. Both the PyPI package and CLI executable are named **`terrakit-iac`**.

---

## Architecture

```mermaid
flowchart TD
    User["Developer / Platform Engineer"] -->|"Interactive Arrow-Key CLI or Flags"| CLI["Layer 1 · terrakit-iac CLI (Python)"]
    Agent["AI Coding Agent (Claude Code / Cursor / Antigravity / Copilot)"] -->|"Reads skills/terrakit-iac/SKILL.md"| CLI

    subgraph Layer1["Layer 1 · Deterministic Constraint Solver"]
        Catalog["Versioned Cloud Catalog\ncatalog/hosting_profiles_v1.json\n(18 Azure / AWS / GCP Profiles)"] --> CLI
        CLI --> Gate{"Budget >= Posture Floor?"}
        Gate -->|"No (Fail-Closed Exit 2)"| Veto["Constraint Veto Report\nExact Shortfall + Cost Drivers +\n2-3 Valid Trade-Offs (Zero Files Written)"]
        Gate -->|"Yes (Exit 0)"| Artifacts["Byte-Deterministic Plan Bundle\nplans/terraform.tfvars.json\nplans/DECISION_REPORT.md"]
    end

    subgraph Layer2["Layer 2 · DRY Secretless IaC Blueprints"]
        Artifacts --> Stacks["6 Posture-Gated Stacks\n{azure, aws, gcp} × {public_rapid, enterprise_hardened}\n+ Terragrunt root.hcl"]
        Stacks --> Modules["Cloud Modules\nNetworking · Compute · PostgreSQL 16 · Edge CDN/WAF · KMS & OIDC"]
        Stacks --> Validate["terrakit-iac validate\nContract Check + tofu/terraform validate + Checkov"]
    end
```

---

## Installation Guide

`terrakit-iac` runs natively on **Ubuntu / Linux**, **macOS**, and **Windows** (Python `3.11+`) and ships with the cloud catalog, blueprints, and portable AI skill bundled inside the wheel.

### Option 1 — Global CLI via `uv` (Recommended)

<details open>
<summary><b>Linux / Ubuntu / WSL / macOS</b></summary>

```bash
# 1. Install uv (skip if already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env

# 2. Install terrakit-iac globally from PyPI
uv tool install terrakit-iac
uv tool update-shell

# (Alternative: install latest main directly from GitHub)
# uv tool install git+https://github.com/Harshil-kumar-4/terrakit-iac.git

# 3. Verify installation
terrakit-iac --version
```
</details>

<details open>
<summary><b>Windows (PowerShell)</b></summary>

```powershell
# 1. Install uv (skip if already installed)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# 2. Install terrakit-iac globally from PyPI (--link-mode copy supports OneDrive folders)
uv tool install terrakit-iac --link-mode copy
uv tool update-shell

# (Alternative: install latest main directly from GitHub)
# uv tool install git+https://github.com/Harshil-kumar-4/terrakit-iac.git --link-mode copy

# 3. Restart PowerShell if prompted, then verify
terrakit-iac --version
```
</details>

### Option 2 — Global CLI via `pipx` or `pip`

```bash
pipx install terrakit-iac
# or inside a virtual environment:
pip install terrakit-iac
```

### Option 3 — Clone for Local Development

```bash
git clone https://github.com/Harshil-kumar-4/terrakit-iac.git
cd terrakit-iac
uv sync
uv run terrakit-iac --version
```

---

## Complete Usage Guide

### 1. Launch the Landing Navigator
Run `terrakit-iac` with no arguments to view the available commands and quickstart prompt:
```bash
terrakit-iac
```

### 2. Guided Interactive Session (Arrow-Key Navigation)
Best for exploring options interactively without memorizing flags:
```bash
terrakit-iac interactive
```
- Navigate options with **`↑` / `↓`** (or number keys `1`–`3`) and confirm with **`Enter`**.
- **Step 1/4:** Pick target cloud (`Azure`, `AWS`, `GCP`).
- **Step 2/4:** Pick security contract (`enterprise_hardened` or `public_rapid`).
- **Step 3/4:** Pick availability tier (`dev_lean`, `balanced`, `prod_ha`).
- **Step 4/4:** Enter your monthly USD budget ceiling (e.g., `300` or `550`).
- If your budget cannot safely support the requested posture, `terrakit-iac` displays a **Constraint Veto** and lets you **select one of the valid trade-offs live** before writing `plans/terraform.tfvars.json` and `plans/DECISION_REPORT.md`.

### 3. Browse the 18-Profile Multi-Cloud Catalog
Compare SKUs, regions, security guardrails, and monthly costs side by side — optionally highlighting which profiles fit a target budget:
```bash
# View all 18 profiles across Azure, AWS, and GCP
terrakit-iac catalog

# Filter by cloud/posture and highlight profiles that fit within $350/mo
terrakit-iac catalog --budget 350
terrakit-iac catalog --cloud aws --posture enterprise_hardened --budget 400
```

### 4. Dry-Run Architecture & Cost Check (`explain`)
Evaluate constraints and inspect the full cost & guardrail breakdown **without writing any files**:
```bash
terrakit-iac explain --cloud aws --posture public_rapid --availability balanced --budget 150

# Machine-readable JSON output for scripts & CI pipelines
terrakit-iac explain --cloud azure --posture enterprise_hardened --budget 150 --json
```

### 5. Generate Deterministic IaC Plan Artifacts (`plan`)
Solve constraints and write byte-deterministic `terraform.tfvars.json` + `DECISION_REPORT.md` into `./plans/` (customizable via `--out`):
```bash
terrakit-iac plan \
  --cloud azure \
  --posture enterprise_hardened \
  --availability prod_ha \
  --budget 550 \
  --env prod
```

| Flag | Values / Default | Purpose |
| :--- | :--- | :--- |
| `--cloud`, `-c` | `azure` \| `aws` \| `gcp` *(required)* | Target cloud provider |
| `--posture`, `-p` | `public_rapid` \| `enterprise_hardened` *(required)* | Network isolation & encryption contract |
| `--budget`, `-b` | Positive USD amount *(required)* | Hard monthly spend ceiling |
| `--availability`, `-a` | `dev_lean` \| `balanced` *(default)* \| `prod_ha` | Redundancy, replica floor & backup window |
| `--region`, `-r` | Cloud region string *(optional)* | Override catalog default region |
| `--env`, `-e` | String *(default: `main`)* | Environment name written into `.tfvars` & resource tags |
| `--out`, `-o` | Path *(default: `plans`)* | Output folder for `terraform.tfvars.json` & `DECISION_REPORT.md` |
| `--theme` | `dark` *(default)* \| `light` | Terminal color palette |
| `--json` | Boolean flag | Print raw JSON verdict to `stdout` |

**Exit Codes (CI & Agent Safe):**
- **`0` (`FEASIBLE`)** — Plan fits budget and satisfies all posture invariants; artifacts written to `plans/`.
- **`2` (`CONSTRAINT_VETO`)** — Budget cannot support the requested posture/availability; **zero `.tfvars` files written**, exact shortfall + 2–3 valid trade-offs returned.
- **`1` (`ERROR`)** — Invalid CLI arguments or malformed custom catalog.

### 6. Validate Blueprints & Provision with OpenTofu / Terraform (`validate`)
Verify stack structure, `.tfvars` security contracts, `tofu validate` / `terraform validate`, and optional `checkov` scans:
```bash
# Validate all 6 bundled multi-cloud stacks
terrakit-iac validate --all

# Validate a specific stack against your generated plans/terraform.tfvars.json
terrakit-iac validate \
  --stack blueprints/three-tier-web/stacks/azure/enterprise_hardened \
  --tfvars plans/terraform.tfvars.json
```

When ready to run a real OpenTofu / Terraform plan from a repository checkout:
```bash
cd blueprints/three-tier-web/stacks/azure/enterprise_hardened
tofu init
tofu plan -var-file=../../../../plans/terraform.tfvars.json
# Or with Terragrunt (automatically reads plans/terraform.tfvars.json via root.hcl):
terragrunt plan
```

### 7. Install the Portable AI Agent Skill (`init-skill`)
Copy `SKILL.md` into any application repository so **Claude Code**, **Cursor**, **Antigravity**, or **GitHub Copilot** gathers constraints and calls `terrakit-iac` instead of inventing unsafe HCL:
```bash
terrakit-iac init-skill --target .agents/skills/terrakit-iac
```
Then prompt your coding agent naturally:
> *"Use terrakit-iac to plan an enterprise_hardened three-tier web stack on GCP with a \$350/mo budget and summarize the decision report."*

---

## Example CLI Verdicts

### Example 1 — `FEASIBLE` Plan (Exit Code `0`)
```text
$ terrakit-iac plan --cloud azure --posture enterprise_hardened --availability prod_ha --budget 550

  ◆ terrakit-iac v0.1.0  ·  catalog v1.0.0  ·  Plan
───────────────────────────────────────────────────────────────────────────────

  ╭─────────────────────────────────────────────────────────────────────────╮
  │  ● FEASIBLE  (exit 0)   ·   azure / enterprise_hardened / prod_ha       │
  │  Regulated production Azure topology with Zone-Redundant HA PostgreSQL, │
  │  Private Link, Front Door Premium WAF, and HSM CMK.                     │
  │                                                                         │
  │  Estimated         Budget           Headroom         Resilience         │
  │  $540.00/mo        $550.00/mo       +$10.00/mo       Multi-AZ HA,       │
  │                                                      3-16x, 35d PITR    │
  │  Budget used  ━━━━━━━━━━━━━━━━━━━━━━━━  98.2%                           │
  ╰─────────────────────────────────────────────────────────────────────────╯

  Guardrails          ✓ Private Endpoints   ✓ WAF   ✓ KMS CMK   ✓ Secretless OIDC   ✓ TLS

  ✓ Written  plans/terraform.tfvars.json
  ✓ Written  plans/DECISION_REPORT.md
  ▸ Stack    blueprints/three-tier-web/stacks/azure/enterprise_hardened
```

### Example 2 — Fail-Closed `CONSTRAINT VETO` (Exit Code `2`)
```text
$ terrakit-iac plan --cloud aws --posture enterprise_hardened --availability prod_ha --budget 300

  ◆ terrakit-iac v0.1.0  ·  catalog v1.0.0  ·  Policy Gate
───────────────────────────────────────────────────────────────────────────────

  ╭─────────────────────────────────────────────────────────────────────────╮
  │  ● CONSTRAINT VETO  (exit 2)   ·   aws / enterprise_hardened / prod_ha  │
  │  Hard Constraint Veto: aws/enterprise_hardened/prod_ha requires         │
  │  $528.00/mo (budget: $300.00/mo; shortfall: $228.00/mo). Terrakit       │
  │  refuses to silently drop Private Endpoints, Managed WAF, or            │
  │  Customer-Managed KMS keys. The minimum viable enterprise_hardened      │
  │  budget on aws (dev_lean) is $186.00/mo.                                │
  │                                                                         │
  │  Budget            Required         Shortfall        Min Posture Floor  │
  │  $300.00/mo        $528.00/mo       +$228.00/mo      $186.00/mo         │
  ╰─────────────────────────────────────────────────────────────────────────╯

  Protected controls  ✓ Private Endpoints   ✓ WAF   ✓ KMS CMK   ✓ Secretless OIDC   ✓ TLS

  CLOSEST VALID TRADE-OFFS
  1. aws / enterprise_hardened / prod_ha   $528.00/mo   +$228.00/mo   ✓ posture preserved
     ▸ terrakit-iac plan --cloud aws --posture enterprise_hardened --availability prod_ha --budget 528
  2. aws / enterprise_hardened / dev_lean   $186.00/mo   fits budget   ✓ posture preserved
     ▸ terrakit-iac plan --cloud aws --posture enterprise_hardened --availability dev_lean --budget 300
  3. aws / public_rapid / balanced   $142.00/mo   fits budget   ! non-prod relaxation
     Drops: private_endpoints, waf, kms_cmk
     ▸ terrakit-iac plan --cloud aws --posture public_rapid --availability balanced --budget 300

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

## Core Engineering Guarantees

1. **Zero Float / Zero LLM Math:** Every component and profile total in `catalog/hosting_profiles_v1.json` is stored as an exact decimal string and summed with Python `Decimal`. Unquoted JSON floats and Python `float` inputs are rejected at validation time.
2. **Fail-Closed Security Posture:** Requesting `--posture enterprise_hardened` under an insufficient `--budget` **always exits `2`** and writes zero files. Even at the HCL layer, `enterprise_hardened` stacks enforce `validation {}` blocks that reject tampered `.tfvars`.
3. **Secretless by Default:** Zero static passwords or access keys in `.tfvars` or HCL — GitHub Actions OIDC, Azure Managed Identity + Entra PostgreSQL auth, AWS IAM Roles + RDS Secrets Manager master secret + IAM DB Auth, and GCP Workload Identity Federation + Cloud SQL IAM Auth.
4. **Byte-Deterministic Artifacts:** Identical intent + catalog version always emit byte-identical LF-normalized `plans/terraform.tfvars.json` and `plans/DECISION_REPORT.md`.

---

## Repository Structure

```text
terrakit-iac/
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
│   └── cli.py                        # Typer CLI entrypoint (`terrakit-iac`)
├── blueprints/three-tier-web/
│   ├── root.hcl                      # DRY Terragrunt root consuming plans/terraform.tfvars.json
│   ├── modules/{azure,aws,gcp}/      # Secretless cloud modules across all 6 architecture layers
│   └── stacks/{azure,aws,gcp}/       # 6 posture-gated stacks (public_rapid & enterprise_hardened)
├── skills/terrakit-iac/
│   └── SKILL.md                      # Portable AI Agent Skill
├── docs/                             # Architecture PRD & Sprint Plan
└── tests/                            # 119 pytest tests across catalog, planner, renderer, CLI & blueprints
```

---

## Local Verification & Testing

```bash
uv run ruff check src tests
uv run mypy src tests
uv run pytest -v
uv run terrakit-iac validate --all --strict-tools
```

## License

MIT © [Harshil Kumar](https://github.com/Harshil-kumar-4)
