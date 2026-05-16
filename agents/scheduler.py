"""Task Scheduler Agent — decomposes code governance tasks into actionable items."""

from dataclasses import dataclass, field
from typing import Any
from .base import BaseAgent, AgentResult


@dataclass
class GovernanceTask:
    """A single code governance task."""
    id: str
    task_type: str        # analyze | refactor | test | review
    target_files: list[str]
    priority: int         # 1-5, 5 being highest
    description: str
    status: str = "pending"
    assigned_agent: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class TaskSchedulerAgent(BaseAgent):
    """Decomposes high-level governance goals into prioritized task queue."""

    def __init__(self, config: dict | None = None):
        super().__init__("TaskScheduler", config)
        self.max_concurrent = self.config.get("max_concurrent_tasks", 5)
        self.task_timeout = self.config.get("task_timeout", 300)

    def execute(self, context: dict[str, Any]) -> AgentResult:
        repo_path = context.get("repo_path")
        if not repo_path:
            return AgentResult(
                agent_name=self.name, success=False,
                errors=["Missing 'repo_path' in context"]
            )

        tasks = []

        # 1. Scan for high-risk files
        risk_files = context.get("risk_files", [])
        for rf in risk_files:
            tasks.append(GovernanceTask(
                id=f"analyze-{rf['path'].replace('/', '-')}",
                task_type="analyze",
                target_files=[rf["path"]],
                priority=min(5, int(rf.get("risk_score", 0.5) * 5) + 1),
                description=f"Analyze high-risk file: {rf['path']}",
                metadata={"risk_score": rf.get("risk_score", 0)}
            ))

        # 2. Check recent commits for hotspots
        recent_commits = context.get("recent_commits", [])
        hotspots = self._find_hotspots(recent_commits)
        for file, count in hotspots.items():
            if not any(t.target_files == [file] for t in tasks):
                tasks.append(GovernanceTask(
                    id=f"hotspot-{file.replace('/', '-')}",
                    task_type="analyze",
                    target_files=[file],
                    priority=min(5, count),
                    description=f"Hotspot file with {count} recent changes",
                    metadata={"change_count": count}
                ))

        # 3. Sort by priority descending
        tasks.sort(key=lambda t: t.priority, reverse=True)

        # 4. Limit concurrency
        active_tasks = tasks[: self.max_concurrent]
        queued_tasks = tasks[self.max_concurrent :]

        self.logger.info(
            f"Created {len(tasks)} tasks: "
            f"{len(active_tasks)} active, {len(queued_tasks)} queued"
        )

        return AgentResult(
            agent_name=self.name,
            success=True,
            data={
                "active_tasks": [self._task_to_dict(t) for t in active_tasks],
                "queued_tasks": [self._task_to_dict(t) for t in queued_tasks],
                "total_count": len(tasks),
            }
        )

    def _find_hotspots(self, commits: list[dict]) -> dict[str, int]:
        """Find files changed most frequently in recent commits."""
        freq: dict[str, int] = {}
        for commit in commits:
            for f in commit.get("files", []):
                freq[f] = freq.get(f, 0) + 1
        # Return files changed more than 3 times
        return {f: c for f, c in freq.items() if c >= 3}

    @staticmethod
    def _task_to_dict(task: GovernanceTask) -> dict:
        return {
            "id": task.id,
            "type": task.task_type,
            "files": task.target_files,
            "priority": task.priority,
            "description": task.description,
            "status": task.status,
        }
