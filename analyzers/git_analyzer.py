"""Git Analyzer — analyzes commit history and identifies code hotspots."""

import os
from typing import Any
from datetime import datetime, timedelta


class GitAnalyzer:
    """Analyzes git repository for commit patterns and hotspots."""

    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self._repo = None

    @property
    def repo(self):
        """Lazy-load git repo object."""
        if self._repo is None:
            try:
                import git
                self._repo = git.Repo(self.repo_path)
            except Exception as e:
                raise RuntimeError(f"Not a git repository: {self.repo_path}") from e
        return self._repo

    def get_recent_commits(self, count: int = 100) -> list[dict]:
        """Get recent commits with metadata."""
        commits = []
        for commit in self.repo.iter_commits(max_count=count):
            commits.append({
                "hash": commit.hexsha[:8],
                "author": str(commit.author),
                "date": datetime.fromtimestamp(commit.committed_date).isoformat(),
                "message": commit.message.strip()[:200],
                "files": list(commit.stats.files.keys()),
                "insertions": commit.stats.total["insertions"],
                "deletions": commit.stats.total["deletions"],
            })
        return commits

    def find_hotspots(self, days: int = 30, min_changes: int = 3) -> list[dict]:
        """Find files changed most frequently in the given period."""
        since = datetime.now() - timedelta(days=days)
        file_freq: dict[str, int] = {}
        file_authors: dict[str, set] = {}

        for commit in self.repo.iter_commits(since=since.strftime("%Y-%m-%d")):
            for f in commit.stats.files:
                file_freq[f] = file_freq.get(f, 0) + 1
                if f not in file_authors:
                    file_authors[f] = set()
                file_authors[f].add(str(commit.author))

        hotspots = []
        for filepath, count in sorted(file_freq.items(), key=lambda x: -x[1]):
            if count >= min_changes:
                hotspots.append({
                    "path": filepath,
                    "changes": count,
                    "authors": len(file_authors.get(filepath, set())),
                    "risk_indicator": "high" if count > 10 else "medium" if count > 5 else "low",
                })

        return hotspots

    def get_bug_fix_commits(self, count: int = 200) -> list[dict]:
        """Identify commits that are likely bug fixes."""
        bug_keywords = ["fix", "bug", "patch", "hotfix", "issue", "error", "crash", "resolve"]
        bug_commits = []

        for commit in self.repo.iter_commits(max_count=count):
            msg = commit.message.lower()
            if any(kw in msg for kw in bug_keywords):
                bug_commits.append({
                    "hash": commit.hexsha[:8],
                    "message": commit.message.strip()[:200],
                    "files": list(commit.stats.files.keys()),
                    "date": datetime.fromtimestamp(commit.committed_date).isoformat(),
                })

        return bug_commits

    def get_file_blame(self, filepath: str) -> dict[str, int]:
        """Get line count by author for a file (blame)."""
        try:
            blame = self.repo.blame("HEAD", filepath)
            author_lines: dict[str, int] = {}
            for commit, lines in blame:
                author = str(commit.author)
                author_lines[author] = author_lines.get(author, 0) + len(lines)
            return author_lines
        except Exception:
            return {}
