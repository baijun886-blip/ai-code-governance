"""Refactor Agent — generates optimized code based on project architecture standards."""

import ast
import textwrap
from typing import Any
from .base import BaseAgent, AgentResult


class RefactorAgent(BaseAgent):
    """Generates refactoring suggestions conforming to project conventions."""

    def __init__(self, config: dict | None = None):
        super().__init__("RefactorAgent", config)
        self.auto_apply = self.config.get("auto_apply", False)
        self.max_file_size = self.config.get("max_file_size", 5000)

    def execute(self, context: dict[str, Any]) -> AgentResult:
        analysis = context.get("analysis_result", {})
        findings = analysis.get("findings", [])
        if not findings:
            return AgentResult(
                agent_name=self.name, success=True,
                data={"patches": [], "message": "No findings to refactor"}
            )

        patches = []
        for finding in findings:
            patch = self._generate_patch(finding, context)
            if patch:
                patches.append(patch)

        return AgentResult(
            agent_name=self.name,
            success=True,
            data={
                "patches": patches,
                "patch_count": len(patches),
                "auto_applied": self.auto_apply,
            }
        )

    def _generate_patch(self, finding: dict, context: dict) -> dict | None:
        """Generate a refactoring patch for a single finding."""
        finding_type = finding.get("type")
        filepath = finding.get("file")
        line = finding.get("line", 0)

        if finding_type == "bare_except":
            return self._fix_bare_except(filepath, line)
        elif finding_type == "long_function":
            return self._suggest_extraction(filepath, line, finding.get("message", ""))
        elif finding_type == "too_many_params":
            return self._suggest_param_object(filepath, line, finding.get("message", ""))
        elif finding_type == "missing_docstring":
            return self._add_docstring_stub(filepath, line, finding.get("message", ""))

        return None

    def _fix_bare_except(self, filepath: str, line: int) -> dict:
        """Suggest replacing bare except with specific exception."""
        return {
            "file": filepath,
            "line": line,
            "type": "replace",
            "description": "Replace 'except:' with 'except Exception:'",
            "old_pattern": "except:",
            "new_code": "except Exception:",
            "rationale": "Bare except catches SystemExit and KeyboardInterrupt. Use 'Exception' as base.",
        }

    def _suggest_extraction(self, filepath: str, line: int, message: str) -> dict:
        """Suggest extracting a long function into smaller pieces."""
        return {
            "file": filepath,
            "line": line,
            "type": "suggest",
            "description": f"Consider splitting this function. {message}",
            "suggestion": textwrap.dedent("""\
                Extract logical blocks into separate private methods:
                  1. Identify distinct responsibilities within the function
                  2. Extract each into a well-named private method
                  3. Replace the original block with a call to the new method
                  4. Ensure extracted methods have clear input/output
            """),
            "rationale": "Functions under 30 lines are easier to test and maintain.",
        }

    def _suggest_param_object(self, filepath: str, line: int, message: str) -> dict:
        """Suggest grouping parameters into a data class."""
        return {
            "file": filepath,
            "line": line,
            "type": "suggest",
            "description": f"Group parameters into a dataclass. {message}",
            "suggestion": textwrap.dedent("""\
                Create a parameters dataclass:
                  @dataclass
                  class FunctionParams:
                      param1: type
                      param2: type
                      ...

                Then accept a single params: FunctionParams argument.
            """),
            "rationale": "Dataclasses make the API self-documenting and easier to extend.",
        }

    def _add_docstring_stub(self, filepath: str, line: int, message: str) -> dict:
        """Suggest adding a docstring."""
        return {
            "file": filepath,
            "line": line,
            "type": "insert",
            "description": f"Add docstring. {message}",
            "new_code": '    """TODO: Add description."""',
            "rationale": "Public functions should have docstrings for maintainability.",
        }
