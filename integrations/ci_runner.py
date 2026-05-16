"""CI Runner — integration with CI/CD pipelines."""

import json
import os
from typing import Any


class CIRunner:
    """Handles CI/CD integration for code governance checks."""

    def __init__(self, config: dict | None = None):
        self.config = config or {}
        self.fail_on_high_risk = self.config.get("fail_on_high_risk", True)
        self.comment_on_pr = self.config.get("comment_on_pr", True)
        self.gate_threshold = self.config.get("gate_threshold", 0.8)

    def run_check(self, evaluation_result: dict) -> dict[str, Any]:
        """Run CI gate check based on evaluation results."""
        overall_risk = evaluation_result.get("overall_risk", 0)
        safe = evaluation_result.get("safe_to_apply", True)

        result = {
            "passed": safe or not self.fail_on_high_risk,
            "risk_score": overall_risk,
            "threshold": self.gate_threshold,
            "evaluations": evaluation_result.get("evaluations", []),
            "recommendation": evaluation_result.get("recommendation", ""),
        }

        # Generate PR comment if enabled
        if self.comment_on_pr:
            result["pr_comment"] = self._format_pr_comment(result)

        return result

    def _format_pr_comment(self, result: dict) -> str:
        """Format a markdown comment for PR review."""
        risk = result["risk_score"]
        level = "🔴 CRITICAL" if risk >= 0.7 else "🟠 HIGH" if risk >= 0.5 else "🟡 MEDIUM" if risk >= 0.3 else "🟢 LOW"

        lines = [
            "## 🤖 AI Code Governance Report",
            "",
            f"**Risk Level:** {level} ({risk:.1%})",
            f"**Gate:** {'✅ PASSED' if result['passed'] else '❌ BLOCKED'}",
            "",
        ]

        if result.get("evaluations"):
            lines.append("### File Analysis")
            lines.append("")
            for ev in result["evaluations"]:
                score = ev.get("risk_score", 0)
                icon = "🔴" if score >= 0.7 else "🟠" if score >= 0.5 else "🟡" if score >= 0.3 else "🟢"
                lines.append(f"- {icon} `{ev.get('file', 'unknown')}` — risk: {score:.1%}")
            lines.append("")

        lines.append(f"> {result.get('recommendation', '')}")
        return "\n".join(lines)

    def export_github_actions(self, result: dict) -> str:
        """Export results as GitHub Actions output."""
        outputs = {
            "risk_score": str(result["risk_score"]),
            "passed": str(result["passed"]).lower(),
            "gate_threshold": str(result["threshold"]),
        }
        lines = []
        for key, value in outputs.items():
            lines.append(f"echo \"{key}={value}\" >> $GITHUB_OUTPUT")
        return "\n".join(lines)

    def write_summary(self, result: dict, output_path: str = "governance-report.json"):
        """Write governance results to a JSON file."""
        with open(output_path, "w") as f:
            json.dump(result, f, indent=2)
