"""Evaluation Agent — risk-scores modifications to prevent large-scale false changes."""

from typing import Any
from .base import BaseAgent, AgentResult


class EvaluationAgent(BaseAgent):
    """Scores modification risk and decides if changes are safe to apply."""

    DEFAULT_WEIGHTS = {
        "complexity": 0.3,
        "bug_history": 0.3,
        "dependency": 0.2,
        "change_frequency": 0.2,
    }

    def __init__(self, config: dict | None = None):
        super().__init__("EvaluationAgent", config)
        self.weights = self.config.get("risk_weights", self.DEFAULT_WEIGHTS)
        self.gate_threshold = self.config.get("gate_threshold", 0.8)

    def execute(self, context: dict[str, Any]) -> AgentResult:
        analysis = context.get("analysis_result", {})
        refactor = context.get("refactor_result", {})
        test_result = context.get("test_result", {})

        patches = refactor.get("patches", [])
        findings = analysis.get("findings", [])

        evaluations = []
        for patch in patches:
            eval_result = self._evaluate_patch(patch, findings, test_result)
            evaluations.append(eval_result)

        overall_risk = self._overall_risk(evaluations)
        safe_to_apply = overall_risk < self.gate_threshold

        return AgentResult(
            agent_name=self.name,
            success=True,
            data={
                "evaluations": evaluations,
                "overall_risk": overall_risk,
                "safe_to_apply": safe_to_apply,
                "gate_threshold": self.gate_threshold,
                "recommendation": self._recommendation(overall_risk, safe_to_apply),
            }
        )

    def _evaluate_patch(
        self, patch: dict, findings: list[dict], test_result: dict
    ) -> dict:
        """Evaluate a single patch for risk."""
        filepath = patch.get("file", "")
        line = patch.get("line", 0)

        # Factor 1: Complexity of the area being changed
        complexity_score = self._complexity_risk(filepath, line, findings)

        # Factor 2: Bug history (from findings severity)
        bug_score = self._bug_history_risk(filepath, findings)

        # Factor 3: Dependency impact
        dep_score = self._dependency_risk(filepath)

        # Factor 4: Change frequency
        freq_score = self._change_freq_risk(filepath)

        weighted_score = (
            self.weights["complexity"] * complexity_score
            + self.weights["bug_history"] * bug_score
            + self.weights["dependency"] * dep_score
            + self.weights["change_frequency"] * freq_score
        )

        return {
            "file": filepath,
            "line": line,
            "risk_score": round(weighted_score, 3),
            "factors": {
                "complexity": complexity_score,
                "bug_history": bug_score,
                "dependency": dep_score,
                "change_frequency": freq_score,
            },
            "tests_passing": test_result.get("suite_result", {}).get("passed", None),
        }

    def _complexity_risk(self, filepath: str, line: int, findings: list[dict]) -> float:
        """Higher complexity near the change = higher risk."""
        related = [f for f in findings if f.get("file") == filepath]
        high_count = sum(1 for f in related if f.get("severity") == "high")
        return min(1.0, high_count * 0.3)

    def _bug_history_risk(self, filepath: str, findings: list[dict]) -> float:
        """More findings in this file = higher historical risk."""
        related = [f for f in findings if f.get("file") == filepath]
        return min(1.0, len(related) * 0.15)

    def _dependency_risk(self, filepath: str) -> float:
        """Files in core/common dirs have higher dependency impact."""
        high_dep_paths = ["core/", "common/", "utils/", "base/", "lib/"]
        if any(p in filepath.replace("\\", "/") for p in high_dep_paths):
            return 0.7
        return 0.2

    def _change_freq_risk(self, filepath: str) -> float:
        """Placeholder — in production, query git log for change frequency."""
        return 0.3

    def _overall_risk(self, evaluations: list[dict]) -> float:
        """Compute overall risk across all patches."""
        if not evaluations:
            return 0.0
        scores = [e["risk_score"] for e in evaluations]
        # Use max risk, not average — one dangerous patch blocks everything
        return round(max(scores), 3)

    def _recommendation(self, risk: float, safe: bool) -> str:
        """Generate human-readable recommendation."""
        if safe:
            if risk < 0.3:
                return "LOW RISK — Safe to auto-apply changes."
            return "MEDIUM RISK — Changes look reasonable. Recommend manual review for high-priority items."
        return (
            f"HIGH RISK (score: {risk}) — Changes exceed safety threshold ({self.gate_threshold}). "
            "Manual review required before applying."
        )
