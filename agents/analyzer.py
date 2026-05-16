"""Analysis Agent — combines static scanning with contextual semantic understanding."""

import ast
import re
from typing import Any
from .base import BaseAgent, AgentResult


class AnalysisAgent(BaseAgent):
    """Identifies potential code issues through static analysis + semantic understanding."""

    # Patterns that indicate potential problems
    SMELL_PATTERNS = {
        "long_function": {"threshold": 50, "severity": "medium"},
        "deep_nesting": {"threshold": 4, "severity": "high"},
        "magic_numbers": {"pattern": r"(?<!\w)\d{2,}(?!\w)", "severity": "low"},
        "todo_fixme": {"pattern": r"#\s*(TODO|FIXME|HACK|XXX)", "severity": "info"},
        "bare_except": {"pattern": r"except\s*:", "severity": "high"},
        "global_var": {"pattern": r"^[A-Z_]+\s*=", "severity": "medium"},
    }

    def __init__(self, config: dict | None = None):
        super().__init__("AnalysisAgent", config)
        self.enable_static = self.config.get("enable_static_scan", True)
        self.enable_semantic = self.config.get("enable_semantic", True)

    def execute(self, context: dict[str, Any]) -> AgentResult:
        task = context.get("current_task", {})
        files = task.get("files", [])
        if not files:
            return AgentResult(
                agent_name=self.name, success=False,
                errors=["No target files in task"]
            )

        findings = []
        for filepath in files:
            content = self._read_file(filepath)
            if content is None:
                continue

            file_findings = []

            if self.enable_static:
                file_findings.extend(self._static_scan(filepath, content))

            if self.enable_semantic:
                file_findings.extend(self._semantic_check(filepath, content))

            findings.extend(file_findings)

        # Compute risk score for this file set
        risk_score = self._compute_risk(findings)

        return AgentResult(
            agent_name=self.name,
            success=True,
            data={
                "findings": findings,
                "risk_score": risk_score,
                "file_count": len(files),
                "finding_count": len(findings),
            }
        )

    def _read_file(self, filepath: str) -> str | None:
        """Read file content safely."""
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except (OSError, IOError) as e:
            self.logger.warning(f"Cannot read {filepath}: {e}")
            return None

    def _static_scan(self, filepath: str, content: str) -> list[dict]:
        """Rule-based static analysis."""
        results = []
        lines = content.split("\n")

        # Check for long functions
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    length = getattr(node, "end_lineno", 0) - node.lineno
                    if length > self.SMELL_PATTERNS["long_function"]["threshold"]:
                        results.append({
                            "type": "long_function",
                            "file": filepath,
                            "line": node.lineno,
                            "message": f"Function '{node.name}' is {length} lines long",
                            "severity": "medium",
                        })
        except SyntaxError:
            pass

        # Regex-based checks
        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            # Bare except
            if re.search(self.SMELL_PATTERNS["bare_except"]["pattern"], line):
                results.append({
                    "type": "bare_except",
                    "file": filepath,
                    "line": line_num,
                    "message": "Bare except clause — should catch specific exceptions",
                    "severity": "high",
                })

            # TODO/FIXME
            match = re.search(self.SMELL_PATTERNS["todo_fixme"]["pattern"], line)
            if match:
                results.append({
                    "type": "todo_fixme",
                    "file": filepath,
                    "line": line_num,
                    "message": f"Found {match.group(1)} marker",
                    "severity": "info",
                })

        return results

    def _semantic_check(self, filepath: str, content: str) -> list[dict]:
        """Higher-level semantic checks (pattern-based, LLM-enhanced in production)."""
        results = []

        # Check for functions with too many parameters
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    arg_count = len(node.args.args)
                    if arg_count > 5:
                        results.append({
                            "type": "too_many_params",
                            "file": filepath,
                            "line": node.lineno,
                            "message": f"Function '{node.name}' has {arg_count} parameters (max recommended: 5)",
                            "severity": "medium",
                        })

                    # Check for missing docstring
                    if not (node.body and isinstance(node.body[0], ast.Expr)
                            and isinstance(node.body[0].value, (ast.Constant, ast.Str))):
                        if not node.name.startswith("_"):
                            results.append({
                                "type": "missing_docstring",
                                "file": filepath,
                                "line": node.lineno,
                                "message": f"Public function '{node.name}' lacks a docstring",
                                "severity": "low",
                            })
        except SyntaxError:
            pass

        return results

    def _compute_risk(self, findings: list[dict]) -> float:
        """Compute overall risk score (0.0 - 1.0)."""
        if not findings:
            return 0.0

        severity_weights = {"high": 0.4, "medium": 0.2, "low": 0.1, "info": 0.02}
        total = sum(severity_weights.get(f["severity"], 0.1) for f in findings)
        return min(1.0, total)
