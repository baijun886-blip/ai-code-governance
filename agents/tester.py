"""Test Agent — auto-generates regression tests and executes verification."""

import os
import subprocess
from typing import Any
from .base import BaseAgent, AgentResult


class TestAgent(BaseAgent):
    """Generates and runs regression tests for code changes."""

    def __init__(self, config: dict | None = None):
        super().__init__("TestAgent", config)
        self.framework = self.config.get("test_framework", "pytest")
        self.coverage_threshold = self.config.get("coverage_threshold", 80)
        self.auto_generate = self.config.get("auto_generate_tests", True)

    def execute(self, context: dict[str, Any]) -> AgentResult:
        patches = context.get("refactor_result", {}).get("patches", [])
        repo_path = context.get("repo_path", ".")

        test_results = []

        for patch in patches:
            if patch.get("type") == "replace":
                # For concrete code changes, generate a test
                test_spec = self._generate_test_spec(patch, repo_path)
                test_results.append(test_spec)

                if self.auto_generate:
                    test_file = self._write_test(test_spec, repo_path)
                    if test_file:
                        run_result = self._run_test(test_file, repo_path)
                        test_results[-1]["run_result"] = run_result

        # Run full test suite if available
        suite_result = self._run_test_suite(repo_path)

        return AgentResult(
            agent_name=self.name,
            success=True,
            data={
                "generated_tests": test_results,
                "suite_result": suite_result,
                "coverage": suite_result.get("coverage", 0),
            }
        )

    def _generate_test_spec(self, patch: dict, repo_path: str) -> dict:
        """Generate a test specification for a patch."""
        filepath = patch.get("file", "")
        line = patch.get("line", 0)
        description = patch.get("description", "")

        # Determine test file path
        rel_path = os.path.relpath(filepath, repo_path) if os.path.isabs(filepath) else filepath
        parts = rel_path.replace("\\", "/").split("/")
        if parts[-1].endswith(".py"):
            test_name = f"test_{parts[-1]}"
            test_dir = os.path.join(repo_path, "tests", *parts[:-1])
        else:
            test_name = f"test_{parts[-1]}"
            test_dir = os.path.join(repo_path, "tests")

        test_path = os.path.join(test_dir, test_name)

        return {
            "source_file": filepath,
            "source_line": line,
            "test_file": test_path,
            "description": f"Regression test: {description}",
            "test_body": self._generate_test_body(patch),
        }

    def _generate_test_body(self, patch: dict) -> str:
        """Generate test code body based on patch type."""
        if patch.get("type") == "replace":
            old = patch.get("old_pattern", "")
            new = patch.get("new_code", "")
            return f'''def test_no_bare_except():
    """Verify bare except clauses are replaced with specific exceptions."""
    import ast
    import inspect

    # Read the source file and verify no bare except
    with open(__file__.replace("tests/", ""), "r") as f:
        source = f.read()

    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            assert node.type is not None, (
                "Found bare except clause — use 'except Exception:' instead"
            )
'''

        return '''def test_placeholder():
    """Placeholder test — implement specific assertions."""
    assert True, "Replace with actual test logic"
'''

    def _write_test(self, test_spec: dict, repo_path: str) -> str | None:
        """Write generated test to file."""
        test_path = test_spec["test_file"]
        test_body = test_spec["test_body"]

        try:
            os.makedirs(os.path.dirname(test_path), exist_ok=True)

            # Don't overwrite existing tests
            if os.path.exists(test_path):
                self.logger.info(f"Test file already exists: {test_path}")
                return test_path

            with open(test_path, "w", encoding="utf-8") as f:
                f.write(f'"""Auto-generated regression tests."""\n\n\n{test_body}\n')

            self.logger.info(f"Generated test: {test_path}")
            return test_path
        except (OSError, IOError) as e:
            self.logger.error(f"Failed to write test {test_path}: {e}")
            return None

    def _run_test(self, test_file: str, repo_path: str) -> dict:
        """Run a single test file."""
        try:
            result = subprocess.run(
                ["python", "-m", "pytest", test_file, "-v", "--tb=short"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=60,
            )
            return {
                "passed": result.returncode == 0,
                "stdout": result.stdout[-2000:],  # Truncate
                "stderr": result.stderr[-1000:],
            }
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return {"passed": False, "error": str(e)}

    def _run_test_suite(self, repo_path: str) -> dict:
        """Run the full test suite with coverage."""
        try:
            result = subprocess.run(
                ["python", "-m", "pytest", "--tb=short", "-q"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=300,
            )
            return {
                "passed": result.returncode == 0,
                "output": result.stdout[-3000:],
                "coverage": 0,  # Would need coverage.py integration
            }
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return {"passed": False, "error": str(e), "coverage": 0}
