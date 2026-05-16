"""Rule Memory — stores and applies historical review rules."""

import json
import os
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReviewRule:
    """A single review rule learned from team history."""
    id: str
    pattern: str              # What to match (file pattern, code pattern, etc.)
    rule_type: str            # style | security | performance | naming
    description: str
    severity: str             # error | warning | info
    auto_fix: str = ""        # Suggested fix if applicable
    source: str = "learned"   # learned | manual | imported
    hit_count: int = 0


class RuleMemory:
    """Stores review rules learned from historical code reviews."""

    def __init__(self, storage_path: str = ".governance/memory"):
        self.storage_path = storage_path
        self.rules_path = os.path.join(storage_path, "review_rules.json")
        self.rules: list[ReviewRule] = []
        self._load()

    def _load(self):
        """Load rules from disk."""
        if os.path.exists(self.rules_path):
            try:
                with open(self.rules_path, "r") as f:
                    data = json.load(f)
                self.rules = [ReviewRule(**r) for r in data]
            except (json.JSONDecodeError, OSError, TypeError):
                pass

    def save(self):
        """Persist rules to disk."""
        os.makedirs(self.storage_path, exist_ok=True)
        data = [
            {
                "id": r.id,
                "pattern": r.pattern,
                "rule_type": r.rule_type,
                "description": r.description,
                "severity": r.severity,
                "auto_fix": r.auto_fix,
                "source": r.source,
                "hit_count": r.hit_count,
            }
            for r in self.rules
        ]
        with open(self.rules_path, "w") as f:
            json.dump(data, f, indent=2)

    def add_rule(self, rule: ReviewRule):
        """Add a new review rule."""
        # Avoid duplicates
        if not any(r.id == rule.id for r in self.rules):
            self.rules.append(rule)
            self.save()

    def check_code(self, filepath: str, content: str) -> list[dict]:
        """Check code against stored review rules."""
        violations = []
        for rule in self.rules:
            if self._matches_rule(filepath, content, rule):
                rule.hit_count += 1
                violations.append({
                    "rule_id": rule.id,
                    "type": rule.rule_type,
                    "severity": rule.severity,
                    "message": rule.description,
                    "auto_fix": rule.auto_fix,
                    "file": filepath,
                })
        if violations:
            self.save()
        return violations

    def _matches_rule(self, filepath: str, content: str, rule: ReviewRule) -> bool:
        """Check if code matches a rule's pattern."""
        import fnmatch
        import re

        # File pattern matching
        if rule.rule_type == "naming":
            return fnmatch.fnmatch(filepath, rule.pattern)

        # Code pattern matching
        try:
            return bool(re.search(rule.pattern, content, re.MULTILINE))
        except re.error:
            return rule.pattern in content

    def get_stats(self) -> dict:
        """Get rule usage statistics."""
        return {
            "total_rules": len(self.rules),
            "by_type": self._count_by("rule_type"),
            "by_severity": self._count_by("severity"),
            "most_triggered": sorted(
                self.rules, key=lambda r: r.hit_count, reverse=True
            )[:5],
        }

    def _count_by(self, attr: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for r in self.rules:
            key = getattr(r, attr, "unknown")
            counts[key] = counts.get(key, 0) + 1
        return counts
