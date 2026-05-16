"""Project Memory Layer — learns team coding style and naming conventions."""

import json
import os
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StyleProfile:
    """Captured coding style preferences."""
    indent_style: str = "spaces"       # spaces | tabs
    indent_size: int = 4
    max_line_length: int = 88
    quote_style: str = "double"        # single | double
    trailing_comma: bool = True
    naming_conventions: dict[str, str] = field(default_factory=lambda: {
        "function": "snake_case",
        "class": "PascalCase",
        "constant": "UPPER_SNAKE",
        "variable": "snake_case",
    })
    import_style: str = "grouped"      # grouped | sorted | scattered
    docstring_style: str = "google"    # google | numpy | sphinx


class StyleMemory:
    """Learns and stores project-specific coding style from existing code."""

    def __init__(self, storage_path: str = ".governance/memory"):
        self.storage_path = storage_path
        self.profile_path = os.path.join(storage_path, "style_profile.json")
        self.profile = StyleProfile()
        self._load()

    def _load(self):
        """Load existing style profile from disk."""
        if os.path.exists(self.profile_path):
            try:
                with open(self.profile_path, "r") as f:
                    data = json.load(f)
                for k, v in data.items():
                    if hasattr(self.profile, k):
                        setattr(self.profile, k, v)
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        """Persist style profile to disk."""
        os.makedirs(self.storage_path, exist_ok=True)
        data = {
            "indent_style": self.profile.indent_style,
            "indent_size": self.profile.indent_size,
            "max_line_length": self.profile.max_line_length,
            "quote_style": self.profile.quote_style,
            "trailing_comma": self.profile.trailing_comma,
            "naming_conventions": self.profile.naming_conventions,
            "import_style": self.profile.import_style,
            "docstring_style": self.profile.docstring_style,
        }
        with open(self.profile_path, "w") as f:
            json.dump(data, f, indent=2)

    def learn_from_files(self, file_paths: list[str], sample_size: int = 50):
        """Analyze existing code to learn style patterns."""
        samples = file_paths[:sample_size]
        indent_counts = {"spaces": 0, "tabs": 0}
        quote_counts = {"single": 0, "double": 0}

        for path in samples:
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except (OSError, IOError):
                continue

            lines = content.split("\n")
            for line in lines[:200]:  # Sample first 200 lines
                if line.startswith("\t"):
                    indent_counts["tabs"] += 1
                elif line.startswith("    "):
                    indent_counts["spaces"] += 1

                if "'" in line and '"' not in line:
                    quote_counts["single"] += 1
                elif '"' in line and "'" not in line:
                    quote_counts["double"] += 1

        self.profile.indent_style = max(indent_counts, key=indent_counts.get)
        self.profile.quote_style = max(quote_counts, key=quote_counts.get)
        self.save()

    def get_suggestions(self) -> dict[str, str]:
        """Get style suggestions based on learned profile."""
        return {
            "indent": f"Use {self.profile.indent_size} {self.profile.indent_style}",
            "quotes": f"Prefer {self.profile.quote_style} quotes",
            "line_length": f"Max {self.profile.max_line_length} characters",
            "docstrings": f"Use {self.profile.docstring_style} style",
            "naming": json.dumps(self.profile.naming_conventions, indent=2),
        }
