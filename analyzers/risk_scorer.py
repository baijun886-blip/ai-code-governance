"""Risk Scorer — computes risk scores for code regions."""

from typing import Any


class RiskScorer:
    """Computes composite risk scores combining multiple signals."""

    def __init__(self, weights: dict[str, float] | None = None):
        self.weights = weights or {
            "complexity": 0.3,
            "bug_history": 0.3,
            "dependency": 0.2,
            "change_frequency": 0.2,
        }

    def score_file(
        self,
        filepath: str,
        findings: list[dict],
        change_count: int = 0,
        dependent_count: int = 0,
    ) -> dict[str, Any]:
        """Compute risk score for a single file."""
        complexity = self._complexity_score(findings)
        bug_hist = self._bug_history_score(findings)
        dependency = self._dependency_score(dependent_count)
        change_freq = self._change_freq_score(change_count)

        weighted = (
            self.weights["complexity"] * complexity
            + self.weights["bug_history"] * bug_hist
            + self.weights["dependency"] * dependency
            + self.weights["change_frequency"] * change_freq
        )

        return {
            "file": filepath,
            "risk_score": round(min(1.0, weighted), 3),
            "level": self._level(weighted),
            "factors": {
                "complexity": round(complexity, 3),
                "bug_history": round(bug_hist, 3),
                "dependency": round(dependency, 3),
                "change_frequency": round(change_freq, 3),
            },
        }

    def _complexity_score(self, findings: list[dict]) -> float:
        severity_weights = {"high": 0.4, "medium": 0.2, "low": 0.08, "info": 0.01}
        total = sum(severity_weights.get(f.get("severity", "low"), 0.1) for f in findings)
        return min(1.0, total)

    def _bug_history_score(self, findings: list[dict]) -> float:
        bug_types = {"bare_except", "todo_fixme", "long_function", "deep_nesting"}
        count = sum(1 for f in findings if f.get("type") in bug_types)
        return min(1.0, count * 0.15)

    def _dependency_score(self, dependent_count: int) -> float:
        if dependent_count > 20:
            return 1.0
        if dependent_count > 10:
            return 0.7
        if dependent_count > 5:
            return 0.4
        return 0.1

    def _change_freq_score(self, change_count: int) -> float:
        if change_count > 20:
            return 1.0
        if change_count > 10:
            return 0.6
        if change_count > 5:
            return 0.3
        return 0.1

    def _level(self, score: float) -> str:
        if score >= 0.7:
            return "critical"
        if score >= 0.5:
            return "high"
        if score >= 0.3:
            return "medium"
        return "low"

    def rank_files(self, file_scores: list[dict]) -> list[dict]:
        """Rank files by risk score descending."""
        return sorted(file_scores, key=lambda x: x["risk_score"], reverse=True)
