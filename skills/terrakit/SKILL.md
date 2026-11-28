---
name: terrakit
description: Constraint-driven multi-cloud IaC planner for Azure, AWS, and GCP. Use whenever the user asks to design, size, estimate, or scaffold cloud infrastructure so deterministic Python solves cost and security posture gates instead of hallucinating HCL or SKUs.
---

# Terrakit — Constraint-Driven Multi-Cloud IaC Planner Skill

> **Core Rule:** AI gathers intent. Deterministic Python (`terrakit`) solves cost & security posture constraints. OpenTofu/Terraform executes DRY blueprints.

## When to Use This Skill
Trigger this skill whenever a user asks to:
- Deploy, architect, size, or estimate a web application across **Azure**, **AWS**, or **GCP**.
- Choose cloud SKUs or Terraform/OpenTofu variables under a monthly budget ceiling.
- Enforce security posture guardrails (`enterprise_hardened` vs. `public_rapid`).

## Constraint-Interview Protocol
Before generating any HCL or `.tfvars`, collect these 4 inputs (ask concisely if missing):
1. **Cloud Provider (`--cloud`)**: `azure` | `aws` | `gcp`
2. **Security Posture (`--posture`)**: `public_rapid` (dev/prototype) | `enterprise_hardened` (Private Endpoints, Managed WAF, Customer-Managed KMS)
3. **Monthly Budget Ceiling (`--budget`)**: positive integer USD/month
4. **Availability Tier (`--availability`)**: `dev_lean` | `balanced` | `prod_ha`

## Execution Steps
1. Run a dry-run rationale check if exploring options:
   ```bash
   terrakit explain --cloud <cloud> --posture <posture> --availability <tier> --budget <usd>
   ```
2. Generate deterministic IaC inputs and decision documentation:
   ```bash
   terrakit plan --cloud <cloud> --posture <posture> --availability <tier> --budget <usd> --out ./out
   ```
3. Inspect the exit code:
   - **Exit `0` (`FEASIBLE`)**: Present the chosen SKUs, monthly cost breakdown, and verified security guardrails from `out/DECISION_REPORT.md` and `out/terraform.tfvars.json`.
   - **Exit `2` (`CONSTRAINT VETO`)**: **STOP.** Do not hand-edit `.tfvars` or silently drop Private Endpoints, WAF, or KMS. Report the exact minimum required budget and present Terrakit's trade-off options to the user for explicit approval.

## Non-Negotiable Safety Rules
- **Never bypass a Terrakit Constraint Veto** or fabricate lower SKU prices.
- **Never put plaintext credentials** into `.tfvars` or HCL; rely on Terrakit's secretless OIDC / Managed Identity / Workload Identity Federation contract.
- **Never run `tofu apply` or `terraform apply`** without explicit human confirmation after reviewing `DECISION_REPORT.md`.
