"""
SwarmDev — Base Agent (v2, Phase 1 fix)

Changes:
- _call_llm: added per-call asyncio.wait_for timeout (CALL_TIMEOUT)
- _extract_json: robust JSON extraction — strips control chars, handles
  partial fences, truncated responses, trailing commas
- max_tokens bumped to 8000 (env-overridable) to reduce truncation
"""

import asyncio
import json
import os
import re
from abc import ABC, abstractmethod
from pathlib import Path
from openai import AsyncOpenAI
from dotenv import load_dotenv

_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(dotenv_path=_ROOT_ENV, override=False)

# Per-LLM-call network timeout (seconds). Separate from the per-agent
# orchestrator timeout so a single hung HTTP request doesn't silently block.
CALL_TIMEOUT = 120


def _make_client() -> tuple[AsyncOpenAI, str]:
    github_token = os.getenv("GITHUB_TOKEN")
    openai_key = os.getenv("OPENAI_API_KEY")

    if github_token and github_token != "your_github_personal_access_token_here":
        client = AsyncOpenAI(
            api_key=github_token,
            base_url="https://models.inference.ai.azure.com",
        )
    elif openai_key:
        client = AsyncOpenAI(api_key=openai_key)
    else:
        raise EnvironmentError(
            "No API key found. Set GITHUB_TOKEN or OPENAI_API_KEY in the root .env file.\n"
            f"  Expected at: {_ROOT_ENV}"
        )
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    return client, model


class BaseAgent(ABC):
    name: str = "base_agent"
    role: str = "Generic Agent"
    start_message: str = "Agent activated..."

    def __init__(self):
        self.client, self.model = _make_client()
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))
        # Increased default to reduce truncated responses
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "8000"))

    @abstractmethod
    def build_system_prompt(self) -> str:
        pass

    @abstractmethod
    def build_user_prompt(self, requirement: str, context: dict) -> str:
        pass

    @abstractmethod
    def parse_response(self, raw_response: str) -> dict:
        pass

    async def run(self, requirement: str, context: dict, project_id: str) -> dict:
        system_prompt = self.build_system_prompt()
        user_prompt = self.build_user_prompt(requirement, context)
        raw = await self._call_llm(system_prompt, user_prompt)
        return self.parse_response(raw)

    async def _call_llm(self, system_prompt: str, user_prompt: str, retries: int = 2) -> str:
        for attempt in range(retries + 1):
            try:
                # Wrap the API call in a timeout so a stalled HTTP connection
                # never blocks the agent indefinitely.
                response = await asyncio.wait_for(
                    self.client.chat.completions.create(
                        model=self.model,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        temperature=self.temperature,
                        max_tokens=self.max_tokens,
                    ),
                    timeout=CALL_TIMEOUT,
                )
                return response.choices[0].message.content or ""
            except asyncio.TimeoutError:
                if attempt < retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise RuntimeError(
                        f"[{self.name}] LLM call timed out after {CALL_TIMEOUT}s "
                        f"(attempt {retries + 1}/{retries + 1})"
                    )
            except Exception as e:
                if attempt < retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise RuntimeError(
                        f"[{self.name}] LLM call failed after {retries} retries: {e}"
                    )

    # ------------------------------------------------------------------
    # JSON extraction — hardened against common LLM output problems:
    #   • Markdown code fences (```json … ```)
    #   • Stray text before/after the JSON object
    #   • Truncated responses (missing closing braces)
    #   • Control characters that break json.loads
    #   • Trailing commas (common in LLM output)
    # ------------------------------------------------------------------
    def _extract_json(self, text: str) -> dict:
        if not text:
            raise ValueError(f"[{self.name}] Empty response from LLM")

        text = text.strip()

        # 1. Strip markdown fences
        if "```json" in text:
            inner = text.split("```json", 1)[1]
            text = inner.split("```", 1)[0].strip()
        elif "```" in text:
            inner = text.split("```", 1)[1]
            text = inner.split("```", 1)[0].strip()

        # 2. Find the outermost JSON object/array boundaries
        start = -1
        for i, ch in enumerate(text):
            if ch in "{[":
                start = i
                break
        if start == -1:
            raise ValueError(
                f"[{self.name}] No JSON object found.\nRaw (first 400): {text[:400]}"
            )

        # Determine the matching closer
        opener = text[start]
        closer = "}" if opener == "{" else "]"

        # Walk from the end to find the last closer
        end = -1
        for i in range(len(text) - 1, start, -1):
            if text[i] == closer:
                end = i
                break

        if end == -1:
            # Truncated response — attempt to close open braces/brackets
            candidate = text[start:]
            candidate = self._close_truncated_json(candidate)
        else:
            candidate = text[start : end + 1]

        # 3. Remove ASCII control characters (except \t \n \r)
        candidate = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", candidate)

        # 4. Remove trailing commas before } or ]
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)

        try:
            return json.loads(candidate)
        except json.JSONDecodeError as e:
            raise ValueError(
                f"[{self.name}] Could not parse JSON: {e}\n"
                f"Candidate (first 600 chars):\n{candidate[:600]}"
            )

    def _close_truncated_json(self, text: str) -> str:
        """Best-effort: balance unclosed braces/brackets in a truncated response."""
        stack = []
        in_string = False
        escape = False
        for ch in text:
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"' and not escape:
                in_string = not in_string
                continue
            if not in_string:
                if ch in "{[":
                    stack.append("}" if ch == "{" else "]")
                elif ch in "}]":
                    if stack and stack[-1] == ch:
                        stack.pop()
        # Close unclosed strings first
        if in_string:
            text += '"'
        # Close unclosed containers in reverse order
        text += "".join(reversed(stack))
        return text

    def _strip_fences(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            end = -1 if lines[-1].strip() == "```" else len(lines)
            text = "\n".join(lines[1:end])
        return text.strip()
