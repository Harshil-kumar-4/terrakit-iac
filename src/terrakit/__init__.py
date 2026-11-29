"""Terrakit-IaC — Constraint-Driven Multi-Cloud IaC Planner."""

from terrakit.catalog import CatalogValidationError, load_catalog
from terrakit.models import (
    AvailabilityTier,
    CloudCatalog,
    CloudProvider,
    ComponentCategory,
    ComponentSpec,
    FeasiblePlan,
    HostingProfile,
    IntentRequest,
    PlanOutcome,
    PlanStatus,
    SecurityControls,
    SecurityPosture,
    TradeOffKind,
    TradeOffOption,
    VetoResult,
    WorkloadType,
)
from terrakit.planner import EXIT_CODE_FEASIBLE, EXIT_CODE_VETO, solve_plan
from terrakit.renderer import (
    DECISION_REPORT_FILENAME,
    TFVARS_FILENAME,
    build_tfvars_dict,
    render_decision_report_md,
    render_tfvars_json,
    write_plan_artifacts,
)
from terrakit.validator import (
    CheckStatus,
    StackValidationResult,
    ValidationCheck,
    discover_all_stacks,
    validate_stack,
)

__version__ = "0.1.0"

__all__ = [
    "DECISION_REPORT_FILENAME",
    "EXIT_CODE_FEASIBLE",
    "EXIT_CODE_VETO",
    "TFVARS_FILENAME",
    "AvailabilityTier",
    "CatalogValidationError",
    "CheckStatus",
    "CloudCatalog",
    "CloudProvider",
    "ComponentCategory",
    "ComponentSpec",
    "FeasiblePlan",
    "HostingProfile",
    "IntentRequest",
    "PlanOutcome",
    "PlanStatus",
    "SecurityControls",
    "SecurityPosture",
    "StackValidationResult",
    "TradeOffKind",
    "TradeOffOption",
    "ValidationCheck",
    "VetoResult",
    "WorkloadType",
    "__version__",
    "build_tfvars_dict",
    "discover_all_stacks",
    "load_catalog",
    "render_decision_report_md",
    "render_tfvars_json",
    "solve_plan",
    "validate_stack",
    "write_plan_artifacts",
]
