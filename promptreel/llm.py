"""Pluggable text backends: Anthropic API (default), any OpenAI-compatible endpoint (Ollama, LM Studio,
vLLM...), or the local `claude` CLI. Each backend has one method: complete(system, prompt) -> str."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


class AnthropicBackend:
    """Claude through the official Anthropic SDK. Credentials: ANTHROPIC_API_KEY (or an `ant auth login` profile)."""

    def __init__(self, model: str = "claude-sonnet-5-5", max_tokens: int = 16000):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover - dependency is declared
            raise LLMError("the anthropic package is missing: pip install anthropic") from e
        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model, self.max_tokens = model, max_tokens

    def complete(self, system: str, prompt: str) -> str:
        a = self.anthropic
        try:
            with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # if one model declines, the API retries on a fallback model
            ) as stream:
                msg = stream.get_final_message()
        except a.AuthenticationError as e:
            raise LLMError("Anthropic rejected the API key. Set ANTHROPIC_API_KEY (see `promptreel doctor`).") from e
        except a.RateLimitError as e:
            raise LLMError("Anthropic rate limit hit; wait a minute and run the same command again.") from e
        except a.APIStatusError as e:
            raise LLMError(f"Anthropic API error {e.status_code}: {e.message}") from e
        except a.APIConnectionError as e:
            raise LLMError(f"could not reach the Anthropic API: {e}") from e
        if msg.stop_reason == "refusal":
            raise LLMError("the model declined this topic. Try a different topic or wording.")
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        if msg.stop_reason == "max_tokens":
            raise LLMError("the reply was cut off (max_tokens). Raise llm.max_tokens in promptreel.toml.")
        return text


class OpenAICompatBackend:
    """POST {base_url}/chat/completions. Works with Ollama (default http://localhost:11434/v1), LM Studio, vLLM, OpenAI."""

    def __init__(self, model: str, base_url: str, api_key_env: str = "OPENAI_API_KEY", max_tokens: int = 16000, timeout: int = 600):
        self.model, self.base_url, self.max_tokens, self.timeout = model, base_url.rstrip("/"), max_tokens, timeout
        self.key = os.environ.get(api_key_env, "")

    def complete(self, system: str, prompt: str) -> str:
        body = {"model": self.model, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(), headers=headers)
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=self.timeout).read())
        except urllib.error.HTTPError as e:
            raise LLMError(f"{self.base_url} answered {e.code}: {e.read()[:300].decode(errors='replace')}") from e
        except urllib.error.URLError as e:
            raise LLMError(f"could not reach {self.base_url} ({e.reason}). Is Ollama running? `ollama serve`") from e
        try:
            return d["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"unexpected reply from {self.base_url}: {str(d)[:300]}") from e


class ClaudeCLIBackend:
    """Runs `claude -p` (Claude Code), so a Claude subscription works without an API key."""

    def __init__(self, model: str = "sonnet", timeout: int = 900):
        self.model, self.timeout = model, timeout
        if not shutil.which("claude"):
            raise LLMError("the `claude` CLI is not on PATH (https://claude.com/claude-code)")

    def complete(self, system: str, prompt: str) -> str:
        cmd = ["claude", "-p", "--output-format", "text", "--system-prompt", system, "--tools", ""]
        if self.model:
            cmd += ["--model", self.model]
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=self.timeout)
        if r.returncode != 0:
            raise LLMError(f"claude CLI failed: {(r.stderr or r.stdout)[-400:]}")
        return r.stdout.strip()


class FakeBackend:
    """Returns canned replies in order (tests and offline demos)."""

    def __init__(self, replies: list[str]):
        self.replies, self.calls = list(replies), []

    def complete(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        if not self.replies:
            raise LLMError("FakeBackend ran out of replies")
        return self.replies.pop(0)


def get_backend(cfg: dict):
    c = cfg["llm"]
    name = c["backend"]
    if name == "anthropic":
        return AnthropicBackend(c["model"], c["max_tokens"])
    if name == "openai":
        return OpenAICompatBackend(c["model"], c["base_url"], c["api_key_env"], c["max_tokens"])
    if name == "claude-cli":
        model = c["model"]
        return ClaudeCLIBackend("sonnet" if model == "claude-sonnet-5-5" else model)
    raise LLMError(f"unknown llm backend '{name}' (use anthropic, openai or claude-cli)")
