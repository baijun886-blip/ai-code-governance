"""LLM Client — unified interface for calling language models."""

import os
from typing import Any


class LLMClient:
    """Unified LLM client supporting OpenAI, Claude, and local models."""

    def __init__(self, config: dict | None = None):
        self.config = config or {}
        self.provider = self.config.get("provider", "openai")
        self.model = self.config.get("model", "gpt-4o")
        self.api_key = self.config.get("api_key") or os.environ.get("LLM_API_KEY", "")
        self.max_tokens = self.config.get("max_tokens", 4096)
        self.temperature = self.config.get("temperature", 0.2)
        self._client = None

    def _get_client(self):
        """Lazy-init the API client."""
        if self._client is None:
            if self.provider == "openai":
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            else:
                raise ValueError(f"Unsupported LLM provider: {self.provider}")
        return self._client

    def analyze_code(self, code: str, context: str = "") -> dict[str, Any]:
        """Send code for semantic analysis."""
        prompt = self._build_analysis_prompt(code, context)
        return self._call(prompt)

    def suggest_refactor(self, code: str, findings: list[dict]) -> dict[str, Any]:
        """Get refactoring suggestions."""
        prompt = self._build_refactor_prompt(code, findings)
        return self._call(prompt)

    def generate_test(self, code: str, function_name: str) -> str:
        """Generate test code for a function."""
        prompt = self._build_test_prompt(code, function_name)
        result = self._call(prompt)
        return result.get("content", "")

    def _call(self, prompt: str) -> dict[str, Any]:
        """Make an LLM API call."""
        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a senior code reviewer. Analyze code and provide actionable suggestions."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
            return {
                "success": True,
                "content": response.choices[0].message.content,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                },
            }
        except Exception as e:
            return {"success": False, "error": str(e), "content": ""}

    def _build_analysis_prompt(self, code: str, context: str) -> str:
        return f"""Analyze the following code for potential issues:
- Code smells and anti-patterns
- Performance concerns
- Security vulnerabilities
- Maintainability issues

Context: {context}

```python
{code}
```

Provide findings as a structured list with severity (high/medium/low)."""

    def _build_refactor_prompt(self, code: str, findings: list[dict]) -> str:
        findings_text = "\n".join(
            f"- [{f.get('severity', 'medium')}] {f.get('message', '')}"
            for f in findings
        )
        return f"""Suggest refactoring for the following code.

Known issues:
{findings_text}

```python
{code}
```

Provide specific, actionable refactoring suggestions with code examples."""

    def _build_test_prompt(self, code: str, function_name: str) -> str:
        return f"""Generate pytest test cases for the function '{function_name}'.

```python
{code}
```

Generate comprehensive tests covering:
- Normal cases
- Edge cases
- Error cases
Return only the test code."""
