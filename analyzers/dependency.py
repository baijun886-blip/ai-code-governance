"""Dependency Analyzer — maps module dependency relationships."""

import ast
import os
from typing import Any


class DependencyAnalyzer:
    """Analyzes import dependencies between modules."""

    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self._graph: dict[str, set[str]] = {}

    def build_dependency_graph(self, file_patterns: list[str] | None = None) -> dict[str, list[str]]:
        """Build a dependency graph of all project modules."""
        patterns = file_patterns or ["*.py"]
        files = self._find_files(patterns)

        for filepath in files:
            deps = self._extract_imports(filepath)
            rel_path = os.path.relpath(filepath, self.repo_path).replace("\\", "/")
            self._graph[rel_path] = deps

        return {k: sorted(v) for k, v in self._graph.items()}

    def get_dependents(self, module: str) -> list[str]:
        """Find all modules that depend on the given module."""
        dependents = []
        for file, deps in self._graph.items():
            if module in deps:
                dependents.append(file)
        return sorted(dependents)

    def get_high_fan_in(self, threshold: int = 5) -> list[dict]:
        """Find modules with many dependents (high fan-in = high impact)."""
        fan_in: dict[str, int] = {}
        for deps in self._graph.values():
            for dep in deps:
                fan_in[dep] = fan_in.get(dep, 0) + 1

        return [
            {"module": mod, "dependents": count}
            for mod, count in sorted(fan_in.items(), key=lambda x: -x[1])
            if count >= threshold
        ]

    def get_high_fan_out(self, threshold: int = 10) -> list[dict]:
        """Find modules with many dependencies (high fan-out = complex)."""
        return [
            {"module": mod, "dependencies": len(deps)}
            for mod, deps in self._graph.items()
            if len(deps) >= threshold
        ]

    def _find_files(self, patterns: list[str]) -> list[str]:
        """Find files matching patterns."""
        import fnmatch
        result = []
        for root, dirs, files in os.walk(self.repo_path):
            # Skip common non-source directories
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "vendor", ".tox", ".mypy_cache",
            }]
            for f in files:
                if any(fnmatch.fnmatch(f, p) for p in patterns):
                    result.append(os.path.join(root, f))
        return result

    def _extract_imports(self, filepath: str) -> set[str]:
        """Extract import statements from a Python file."""
        imports = set()
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module.split(".")[0])
        except (SyntaxError, OSError):
            pass

        return imports
