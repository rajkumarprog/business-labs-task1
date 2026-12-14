"""Optional Claude calls (answer writing and screenshot description).

Only used when ANTHROPIC_API_KEY is set.
Without it, the Knowledge Brain still works with local extractive answers.
"""

from __future__ import annotations

import os
from pathlib import Path

import anthropic

PROMPTS_DIR = Path(__file__).parent / "prompts"
MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("CLAUDE_EFFORT", "medium")


def claude_enabled() -> bool:
    if os.getenv("BRAIN_USE_CLAUDE", "1") == "0":
        return False
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def load_prompt(name: str) -> str:
    """Prompts live in versioned files, e.g. answer_v1.md, so a change can be compared and undone."""
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


async def ask_claude(system: str, content: list[dict], max_tokens: int = 2000) -> str:
    """One Messages API call. Returns the text, or "" if Claude declined."""
    client = anthropic.AsyncAnthropic()
    response = await client.beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        output_config={"effort": EFFORT},
        # If the model declines for a safety reason, the API retries on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
    )
    if response.stop_reason == "refusal":
        return ""
    return "".join(block.text for block in response.content if block.type == "text")


async def describe_image(image_url: str, article_title: str) -> str:
    system = load_prompt("describe_image_v1.md")
    content = [
        {"type": "image", "source": {"type": "url", "url": image_url}},
        {"type": "text", "text": f"This screenshot is from the help article: {article_title}"},
    ]
    return (await ask_claude(system, content, max_tokens=600)).strip()
