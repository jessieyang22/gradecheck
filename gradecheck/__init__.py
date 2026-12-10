"""gradecheck: check whether your AI grader can be trusted, then measure with it."""

__version__ = "0.1.0"

from .data import load, to_label
from .stats import cohen_kappa, fleiss_kappa, wilson_interval, mcnemar_exact
from .calibrate import calibrate
from .estimate import corrected_pass_rate, ppi_pass_rate, plan_sample_size
from .diagnose import diagnose
from .compare import compare_models
from .graders import GRADERS, numeric_match, parse_number

__all__ = [
    "load", "to_label", "cohen_kappa", "fleiss_kappa", "wilson_interval",
    "mcnemar_exact", "calibrate", "corrected_pass_rate", "ppi_pass_rate",
    "plan_sample_size", "diagnose", "compare_models", "GRADERS",
    "numeric_match", "parse_number",
]
