"""OpenTofu/Terraform stack validator, tfvars contract verifier, and optional Checkov runner."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from terrakit.models import CloudProvider, SecurityPosture

REQUIRED_TFVARS_KEYS: Final[tuple[str, ...]] = (
    "availability_tier",
    "backup_retention_days",
    "cloud",
    "component_monthly_costs_usd",
    "component_services",
    "component_skus",
    "enable_kms_cmk",
    "enable_private_endpoints",
    "enable_waf",
    "environment_name",
    "high_availability",
    "max_replicas",
    "min_replicas",
    "region",
    "secretless_oidc",
    "security_posture",
    "stack_path",
    "terrakit_metadata",
    "tls_enforced",
    "workload",
)

_FORBIDDEN_SECRET_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r'administrator_password\s*=\s*"[^"]+'),
    re.compile(r'master_password\s*=\s*"[^"]+'),
    re.compile(r'access_key\s*=\s*"AKIA'),
    re.compile(r'client_secret\s*=\s*"[^"]+'),
)

_VARIABLE_DECL_RE: Final[re.Pattern[str]] = re.compile(
    r'^\s*variable\s+"([^"]+)"\s*\{',
    re.MULTILINE,
)


class CheckStatus(StrEnum):
    """Outcome of a single validation check."""

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class ValidationCheck:
    """Individual blueprint, tfvars, OpenTofu/Terraform, or Checkov check result."""

    name: str
    status: CheckStatus
    detail: str


@dataclass(frozen=True)
class StackValidationResult:
    """Validation outcome for a single cloud/posture blueprint stack."""

    stack_path: Path
    cloud: str | None
    posture: str | None
    contract_passed: bool
    iac_tool: str | None
    iac_passed: bool | None
    checkov_passed: bool | None
    tfvars_checked: Path | None
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    checks: tuple[ValidationCheck, ...]

    @property
    def passed(self) -> bool:
        """Return True iff every executed validation stage succeeded."""
        return (
            self.contract_passed
            and (self.iac_passed is not False)
            and (self.checkov_passed is not False)
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation outcome into deterministic JSON-compatible primitives."""
        return {
            "stack_path": self.stack_path.as_posix(),
            "cloud": self.cloud,
            "posture": self.posture,
            "passed": self.passed,
            "contract_passed": self.contract_passed,
            "iac_tool": self.iac_tool,
            "iac_passed": self.iac_passed,
            "checkov_passed": self.checkov_passed,
            "tfvars_checked": self.tfvars_checked.as_posix() if self.tfvars_checked else None,
            "checks": [
                {
                    "name": chk.name,
                    "status": chk.status.value,
                    "detail": chk.detail,
                }
                for chk in self.checks
            ],
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


def resolve_blueprints_root() -> Path:
    """Locate blueprints/three-tier-web from repository checkout or wheel bundle."""
    package_dir = Path(__file__).resolve().parent
    repo_candidate = package_dir.parents[1] / "blueprints" / "three-tier-web"
    if repo_candidate.is_dir():
        return repo_candidate

    bundled_candidate = package_dir / "_bundled_blueprints" / "three-tier-web"
    if bundled_candidate.is_dir():
        return bundled_candidate

    raise FileNotFoundError(
        f"Blueprints directory not found at {repo_candidate} or {bundled_candidate}."
    )


def discover_all_stacks(blueprints_root: Path | None = None) -> tuple[Path, ...]:
    """Return all 6 canonical v1 stacks in deterministic cloud/posture order."""
    root = blueprints_root if blueprints_root is not None else resolve_blueprints_root()
    if (root / "blueprints" / "three-tier-web").is_dir():
        root = root / "blueprints" / "three-tier-web"

    stacks: list[Path] = []
    for cloud in CloudProvider:
        for posture in SecurityPosture:
            candidate = root / "stacks" / cloud.value / posture.value
            if not candidate.is_dir():
                raise FileNotFoundError(f"Expected blueprint stack missing at {candidate}")
            stacks.append(candidate)
    return tuple(stacks)


def discover_iac_binary() -> tuple[str, Path] | None:
    """Locate `tofu` (preferred) or `terraform` on PATH or Windows WinGet paths."""
    candidates: tuple[str, ...] = ("tofu", "terraform")
    for name in candidates:
        found = shutil.which(name)
        if found:
            return name, Path(found)

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            winget_root = Path(local_app_data) / "Microsoft" / "WinGet"
            links_dir = winget_root / "Links"
            for name in candidates:
                exe = links_dir / f"{name}.exe"
                if exe.is_file():
                    return name, exe
            packages_dir = winget_root / "Packages"
            if packages_dir.is_dir():
                for name in candidates:
                    for match in packages_dir.glob(f"**/{name}.exe"):
                        if match.is_file():
                            return name, match
    return None


def discover_checkov_binary() -> Path | None:
    """Locate optional `checkov` binary on PATH."""
    found = shutil.which("checkov")
    return Path(found) if found else None


def _extract_declared_variables(variables_tf: Path) -> set[str]:
    text = variables_tf.read_text(encoding="utf-8")
    return set(_VARIABLE_DECL_RE.findall(text))


def _scan_hcl_for_hardcoded_secrets(directory: Path) -> str | None:
    for tf_file in sorted(directory.glob("*.tf")):
        content = tf_file.read_text(encoding="utf-8")
        for pattern in _FORBIDDEN_SECRET_PATTERNS:
            if pattern.search(content):
                return f"Potential hardcoded secret detected in {tf_file.name}."
    return None


def validate_stack_structure(stack_dir: Path) -> ValidationCheck:
    """Verify stack files, Terragrunt wrapper, module target, secretless HCL, and 20 vars."""
    if not stack_dir.is_dir():
        return ValidationCheck(
            name="stack_structure",
            status=CheckStatus.FAILED,
            detail=f"Stack directory does not exist: {stack_dir}",
        )

    missing_files = [
        fname
        for fname in ("main.tf", "variables.tf", "terragrunt.hcl")
        if not (stack_dir / fname).is_file()
    ]
    if missing_files:
        return ValidationCheck(
            name="stack_structure",
            status=CheckStatus.FAILED,
            detail=f"Missing required stack files: {', '.join(missing_files)}",
        )

    declared = _extract_declared_variables(stack_dir / "variables.tf")
    missing_vars = [key for key in REQUIRED_TFVARS_KEYS if key not in declared]
    if missing_vars:
        return ValidationCheck(
            name="stack_structure",
            status=CheckStatus.FAILED,
            detail=f"variables.tf missing Terrakit keys: {', '.join(missing_vars)}",
        )

    secret_err = _scan_hcl_for_hardcoded_secrets(stack_dir)
    if secret_err is not None:
        return ValidationCheck(
            name="stack_structure",
            status=CheckStatus.FAILED,
            detail=secret_err,
        )

    cloud_name = stack_dir.parent.name
    if cloud_name in {c.value for c in CloudProvider} and len(stack_dir.parents) >= 3:
        module_dir = stack_dir.parents[2] / "modules" / cloud_name
        missing_mod = [
            fname
            for fname in ("versions.tf", "variables.tf", "main.tf", "outputs.tf")
            if not (module_dir / fname).is_file()
        ]
        if missing_mod:
            return ValidationCheck(
                name="stack_structure",
                status=CheckStatus.FAILED,
                detail=f"Module {module_dir} missing files: {', '.join(missing_mod)}",
            )
        mod_secret_err = _scan_hcl_for_hardcoded_secrets(module_dir)
        if mod_secret_err is not None:
            return ValidationCheck(
                name="stack_structure",
                status=CheckStatus.FAILED,
                detail=mod_secret_err,
            )

    return ValidationCheck(
        name="stack_structure",
        status=CheckStatus.PASSED,
        detail=(
            f"Stack layout, Terragrunt wrapper, and all "
            f"{len(REQUIRED_TFVARS_KEYS)} tfvars keys verified."
        ),
    )


def _reject_float_token(raw: str) -> Any:
    raise ValueError(f"Unquoted float literal {raw!r} forbidden in terraform.tfvars.json.")


def validate_tfvars_contract(tfvars_path: Path, stack_dir: Path) -> ValidationCheck:
    """Validate that a generated terraform.tfvars.json obeys schema and posture invariants."""
    if not tfvars_path.is_file():
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail=f"tfvars file not found: {tfvars_path}",
        )

    try:
        payload = json.loads(
            tfvars_path.read_text(encoding="utf-8"),
            parse_float=_reject_float_token,
        )
    except (OSError, ValueError) as exc:
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail=f"Invalid tfvars JSON: {exc}",
        )

    if not isinstance(payload, dict):
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail="tfvars root must be a JSON object.",
        )

    missing = [key for key in REQUIRED_TFVARS_KEYS if key not in payload]
    if missing:
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail=f"tfvars missing required keys: {', '.join(missing)}",
        )

    if payload.get("secretless_oidc") is not True or payload.get("tls_enforced") is not True:
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail="tfvars violates mandatory secretless_oidc=true / tls_enforced=true invariants.",
        )

    stack_posture = stack_dir.name
    stack_cloud = stack_dir.parent.name
    if stack_cloud in {c.value for c in CloudProvider} and payload.get("cloud") != stack_cloud:
        return ValidationCheck(
            name="tfvars_contract",
            status=CheckStatus.FAILED,
            detail=(
                f"Cloud mismatch: tfvars has cloud={payload.get('cloud')!r}, "
                f"stack expects {stack_cloud!r}."
            ),
        )

    if stack_posture in {p.value for p in SecurityPosture}:
        if payload.get("security_posture") != stack_posture:
            return ValidationCheck(
                name="tfvars_contract",
                status=CheckStatus.FAILED,
                detail=(
                    f"Posture mismatch: tfvars has security_posture="
                    f"{payload.get('security_posture')!r}, stack requires {stack_posture!r}."
                ),
            )
        if stack_posture == SecurityPosture.ENTERPRISE_HARDENED.value:
            disabled_controls = [
                flag
                for flag in ("enable_private_endpoints", "enable_waf", "enable_kms_cmk")
                if payload.get(flag) is not True
            ]
            if disabled_controls:
                joined = ", ".join(disabled_controls)
                return ValidationCheck(
                    name="tfvars_contract",
                    status=CheckStatus.FAILED,
                    detail=(
                        f"Fail-closed gate: enterprise_hardened tfvars disabled mandatory "
                        f"controls: {joined}."
                    ),
                )

    return ValidationCheck(
        name="tfvars_contract",
        status=CheckStatus.PASSED,
        detail=f"{tfvars_path.name} matches {stack_cloud}/{stack_posture} schema & guardrails.",
    )


def run_iac_validate(
    stack_dir: Path,
    *,
    reinit: bool = False,
) -> tuple[str | None, ValidationCheck, tuple[str, ...]]:
    """Run `<tofu|terraform> init -backend=false` (if needed) and `validate -json`."""
    discovered = discover_iac_binary()
    if discovered is None:
        return (
            None,
            ValidationCheck(
                name="iac_validate",
                status=CheckStatus.SKIPPED,
                detail="Neither tofu nor terraform found on PATH.",
            ),
            (),
        )

    tool_name, binary = discovered
    temp_root = Path(tempfile.gettempdir())
    plugin_cache = temp_root / "terrakit-tf-plugin-cache"
    plugin_cache.mkdir(parents=True, exist_ok=True)

    stack_digest = hashlib.sha256(str(stack_dir.resolve()).encode("utf-8")).hexdigest()[:12]
    slug = f"{stack_dir.parent.name}-{stack_dir.name}-{stack_digest}"
    data_dir = temp_root / "terrakit-tf-data" / slug
    data_dir.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["TF_IN_AUTOMATION"] = "1"
    env["TF_PLUGIN_CACHE_DIR"] = str(plugin_cache)
    env["TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE"] = "1"
    env["TF_DATA_DIR"] = str(data_dir)

    providers_dir = data_dir / "providers"
    lock_file = stack_dir / ".terraform.lock.hcl"
    had_lockfile = lock_file.is_file()

    try:
        if reinit or not providers_dir.is_dir() or not had_lockfile:
            init_cmd = [str(binary), "init", "-backend=false", "-input=false", "-no-color"]
            init_proc = subprocess.run(
                init_cmd,
                cwd=stack_dir,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            if init_proc.returncode != 0:
                err_msg = (init_proc.stderr or init_proc.stdout).strip().splitlines()
                short_err = err_msg[-1] if err_msg else "init failed"
                return (
                    tool_name,
                    ValidationCheck(
                        name="iac_validate",
                        status=CheckStatus.FAILED,
                        detail=f"{tool_name} init -backend=false failed: {short_err}",
                    ),
                    (),
                )

        val_cmd = [str(binary), "validate", "-json", "-no-color"]
        val_proc = subprocess.run(
            val_cmd,
            cwd=stack_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        if not had_lockfile and lock_file.is_file():
            lock_file.unlink(missing_ok=True)

    try:
        parsed = json.loads(val_proc.stdout)
    except json.JSONDecodeError:
        raw_err = (val_proc.stderr or val_proc.stdout).strip()
        return (
            tool_name,
            ValidationCheck(
                name="iac_validate",
                status=CheckStatus.FAILED,
                detail=f"{tool_name} validate returned non-JSON output: {raw_err[:200]}",
            ),
            (),
        )

    diags = parsed.get("diagnostics", [])
    warn_msgs = tuple(
        str(d.get("summary", "warning"))
        for d in diags
        if isinstance(d, dict) and d.get("severity") == "warning"
    )

    if val_proc.returncode == 0 and parsed.get("valid") is True:
        warn_suffix = f" ({len(warn_msgs)} warning(s))" if warn_msgs else ""
        return (
            tool_name,
            ValidationCheck(
                name="iac_validate",
                status=CheckStatus.PASSED,
                detail=f"{tool_name} validate succeeded cleanly{warn_suffix}.",
            ),
            warn_msgs,
        )

    summaries = [
        f"{d.get('summary', 'error')}: {d.get('detail', '')}".strip(": ")
        for d in diags
        if isinstance(d, dict) and d.get("severity") == "error"
    ]
    detail_text = "; ".join(summaries[:3]) if summaries else f"{tool_name} validate failed."
    return (
        tool_name,
        ValidationCheck(
            name="iac_validate",
            status=CheckStatus.FAILED,
            detail=detail_text,
        ),
        warn_msgs,
    )


def run_checkov_scan(stack_dir: Path) -> ValidationCheck:
    """Run optional Checkov IaC security policy scan on a stack directory."""
    binary = discover_checkov_binary()
    if binary is None:
        return ValidationCheck(
            name="checkov_policy",
            status=CheckStatus.SKIPPED,
            detail="checkov not installed (optional policy scan skipped).",
        )

    proc = subprocess.run(
        [str(binary), "-d", str(stack_dir), "--framework", "terraform", "--quiet", "--compact"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0:
        return ValidationCheck(
            name="checkov_policy",
            status=CheckStatus.PASSED,
            detail="checkov terraform policy scan passed.",
        )
    snippet = (proc.stdout or proc.stderr).strip().splitlines()
    summary = snippet[-1] if snippet else "checkov reported policy findings."
    return ValidationCheck(
        name="checkov_policy",
        status=CheckStatus.FAILED,
        detail=summary[:200],
    )


def validate_stack(
    stack_dir: Path,
    *,
    tfvars_path: Path | None = None,
    run_checkov: bool = False,
    require_iac_cli: bool = False,
    skip_iac_cli: bool = False,
    reinit: bool = False,
) -> StackValidationResult:
    """Run structural, tfvars contract, OpenTofu/Terraform, and optional Checkov checks."""
    checks: list[ValidationCheck] = []
    errors: list[str] = []
    warnings: list[str] = []

    cloud_candidate = stack_dir.parent.name if len(stack_dir.parts) >= 2 else None
    posture_candidate = stack_dir.name if stack_dir.parts else None
    cloud = cloud_candidate if cloud_candidate in {c.value for c in CloudProvider} else None
    posture = posture_candidate if posture_candidate in {p.value for p in SecurityPosture} else None

    structure_check = validate_stack_structure(stack_dir)
    checks.append(structure_check)
    contract_ok = structure_check.status == CheckStatus.PASSED
    if not contract_ok:
        errors.append(structure_check.detail)

    if tfvars_path is not None:
        tfvars_check = validate_tfvars_contract(tfvars_path, stack_dir)
        checks.append(tfvars_check)
        if tfvars_check.status == CheckStatus.FAILED:
            contract_ok = False
            errors.append(tfvars_check.detail)

    iac_tool: str | None = None
    iac_passed: bool | None = None
    if not skip_iac_cli and structure_check.status == CheckStatus.PASSED:
        iac_tool, iac_check, iac_warnings = run_iac_validate(stack_dir, reinit=reinit)
        warnings.extend(iac_warnings)
        if require_iac_cli and iac_check.status == CheckStatus.SKIPPED:
            iac_check = ValidationCheck(
                name="iac_validate",
                status=CheckStatus.FAILED,
                detail="Strict mode: neither tofu nor terraform is installed.",
            )
        checks.append(iac_check)
        if iac_check.status == CheckStatus.PASSED:
            iac_passed = True
        elif iac_check.status == CheckStatus.FAILED:
            iac_passed = False
            errors.append(iac_check.detail)

    checkov_passed: bool | None = None
    if run_checkov and structure_check.status == CheckStatus.PASSED:
        chk = run_checkov_scan(stack_dir)
        checks.append(chk)
        if chk.status == CheckStatus.PASSED:
            checkov_passed = True
        elif chk.status == CheckStatus.FAILED:
            checkov_passed = False
            errors.append(chk.detail)

    return StackValidationResult(
        stack_path=stack_dir,
        cloud=cloud,
        posture=posture,
        contract_passed=contract_ok,
        iac_tool=iac_tool,
        iac_passed=iac_passed,
        checkov_passed=checkov_passed,
        tfvars_checked=tfvars_path,
        errors=tuple(errors),
        warnings=tuple(warnings),
        checks=tuple(checks),
    )
