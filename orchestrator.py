"""Main Orchestrator — coordinates all agents in the governance pipeline."""

import logging
import time
from typing import Any

from agents import (
    TaskSchedulerAgent,
    AnalysisAgent,
    RefactorAgent,
    TestAgent,
    EvaluationAgent,
    AgentResult,
)
from analyzers import GitAnalyzer, DependencyAnalyzer, RiskScorer
from memory import StyleMemory, RuleMemory
from integrations import CIRunner

logger = logging.getLogger(__name__)


class GovernanceOrchestrator:
    """Coordinates the multi-agent code governance pipeline.

    Pipeline:
        1. GitAnalyzer collects repo data
        2. TaskScheduler decomposes into prioritized tasks
        3. AnalysisAgent scans each task (static + semantic)
        4. RefactorAgent generates optimization patches
        5. TestAgent creates and runs regression tests
        6. EvaluationAgent risk-scores all changes
        7. CIRunner gates the results
    """

    def __init__(self, repo_path: str, config: dict | None = None):
        self.repo_path = repo_path
        self.config = config or {}

        # Initialize agents
        agent_cfg = self.config.get("agents", {})
        self.scheduler = TaskSchedulerAgent(agent_cfg.get("scheduler", {}))
        self.analyzer = AnalysisAgent(agent_cfg.get("analyzer", {}))
        self.refactorer = RefactorAgent(agent_cfg.get("refactorer", {}))
        self.tester = TestAgent(agent_cfg.get("tester", {}))
        self.evaluator = EvaluationAgent(agent_cfg.get("evaluator", {}))

        # Initialize engines
        self.git = GitAnalyzer(repo_path)
        self.dependency = DependencyAnalyzer(repo_path)
        self.risk_scorer = RiskScorer(self.config.get("agents", {}).get("evaluator", {}).get("risk_weights"))

        # Memory layer
        mem_cfg = self.config.get("memory", {})
        mem_path = mem_cfg.get("storage_path", ".governance/memory")
        self.style_memory = StyleMemory(mem_path)
        self.rule_memory = RuleMemory(mem_path)

        # CI integration
        self.ci_runner = CIRunner(self.config.get("ci", {}))

    def run(self, max_commits: int = 100, ci_mode: bool = False) -> dict[str, Any]:
        """Execute the full governance pipeline.

        Args:
            max_commits: Number of recent commits to analyze.
            ci_mode: If True, apply CI gate checks.

        Returns:
            Complete governance report.
        """
        start = time.time()
        report = {"repo": self.repo_path, "stages": {}}

        # Stage 1: Gather repository data
        logger.info("Stage 1: Gathering repository data...")
        repo_data = self._gather_repo_data(max_commits)
        report["stages"]["data_collection"] = {
            "commits_analyzed": len(repo_data["commits"]),
            "hotspots_found": len(repo_data["hotspots"]),
            "dependency_modules": len(repo_data["dep_graph"]),
        }

        # Stage 2: Schedule tasks
        logger.info("Stage 2: Scheduling governance tasks...")
        scheduler_result = self.scheduler.execute({
            "repo_path": self.repo_path,
            "risk_files": repo_data["hotspots"],
            "recent_commits": repo_data["commits"],
        })
        report["stages"]["scheduling"] = scheduler_result.data
        self._log_result("TaskScheduler", scheduler_result)

        # Stage 3: Analyze each task
        logger.info("Stage 3: Analyzing code...")
        all_findings = []
        tasks = scheduler_result.data.get("active_tasks", [])
        for task in tasks:
            analysis_result = self.analyzer.execute({
                "current_task": task,
                "repo_path": self.repo_path,
            })
            all_findings.extend(analysis_result.data.get("findings", []))

        report["stages"]["analysis"] = {
            "total_findings": len(all_findings),
            "by_severity": self._count_by_key(all_findings, "severity"),
            "by_type": self._count_by_key(all_findings, "type"),
        }

        # Stage 4: Generate refactoring patches
        logger.info("Stage 4: Generating refactoring suggestions...")
        refactor_result = self.refactorer.execute({
            "analysis_result": {"findings": all_findings},
            "memory": self.style_memory.get_suggestions(),
        })
        report["stages"]["refactoring"] = refactor_result.data
        self._log_result("RefactorAgent", refactor_result)

        # Stage 5: Generate and run tests
        logger.info("Stage 5: Running tests...")
        test_result = self.tester.execute({
            "refactor_result": refactor_result.data,
            "repo_path": self.repo_path,
        })
        report["stages"]["testing"] = test_result.data
        self._log_result("TestAgent", test_result)

        # Stage 6: Evaluate risk
        logger.info("Stage 6: Evaluating risk...")
        eval_result = self.evaluator.execute({
            "analysis_result": {"findings": all_findings},
            "refactor_result": refactor_result.data,
            "test_result": test_result.data,
        })
        report["stages"]["evaluation"] = eval_result.data
        self._log_result("EvaluationAgent", eval_result)

        # Stage 7: CI gate (if in CI mode)
        if ci_mode:
            logger.info("Stage 7: CI gate check...")
            ci_result = self.ci_runner.run_check(eval_result.data)
            report["stages"]["ci_gate"] = ci_result

        elapsed = time.time() - start
        report["duration_seconds"] = round(elapsed, 2)
        report["overall_risk"] = eval_result.data.get("overall_risk", 0)
        report["safe_to_apply"] = eval_result.data.get("safe_to_apply", False)

        logger.info(f"Governance pipeline completed in {elapsed:.1f}s")
        return report

    def _gather_repo_data(self, max_commits: int) -> dict:
        """Collect all repository data needed for analysis."""
        commits = self.git.get_recent_commits(max_commits)
        hotspots = self.git.find_hotspots(days=30, min_changes=3)
        bug_commits = self.git.get_bug_fix_commits(max_commits)
        dep_graph = self.dependency.build_dependency_graph()

        # Add risk scores to hotspots
        for hs in hotspots:
            file_findings = []  # Would be populated from rule_memory
            score = self.risk_scorer.score_file(
                hs["path"], file_findings,
                change_count=hs["changes"],
                dependent_count=0,
            )
            hs["risk_score"] = score["risk_score"]
            hs["risk_level"] = score["level"]

        return {
            "commits": commits,
            "hotspots": hotspots,
            "bug_commits": bug_commits,
            "dep_graph": dep_graph,
        }

    def _log_result(self, agent_name: str, result: AgentResult):
        """Log agent result."""
        if result.success:
            logger.info(f"  ✓ {agent_name} completed")
        else:
            logger.warning(f"  ✗ {agent_name} failed: {result.errors}")

    @staticmethod
    def _count_by_key(items: list[dict], key: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in items:
            val = item.get(key, "unknown")
            counts[val] = counts.get(val, 0) + 1
        return counts
