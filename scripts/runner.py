from __future__ import annotations

import asyncio
import sys
import time
from dataclasses import dataclass, field

import ollama

from loader import Passage
from prompter import build_prompts


@dataclass
class TaskResult:
    passage_id: str
    task_label: str
    model: str
    response_text: str
    input_messages: list[dict]
    duration_seconds: float = field(default=0.0)


@dataclass
class BenchConfig:
    model: str
    languages: list[str]
    tasks: list[str]
    difficulty: str | None
    host: str
    concurrency: int
    timeout: int
    output_dir: str


async def run_all(
    passages: list[Passage],
    config: BenchConfig,
    templates: dict,
    personas: dict,
    skip: set[tuple[str, str]] | None = None,
) -> tuple[list[TaskResult], float]:
    """Run all benchmark tasks. Returns (results, total_duration_seconds).

    skip: set of (passage_id, task_label) pairs to exclude (used by --resume).
    """
    client = ollama.AsyncClient(host=config.host, timeout=float(config.timeout))
    semaphore = asyncio.Semaphore(config.concurrency)

    async def run_one(
        passage: Passage, task_label: str, messages: list[dict]
    ) -> TaskResult:
        async with semaphore:
            t0 = time.monotonic()
            try:
                response = await client.chat(
                    model=config.model,
                    messages=messages,
                    options={"temperature": 0.2},
                )
                return TaskResult(
                    passage_id=passage.id,
                    task_label=task_label,
                    model=config.model,
                    response_text=response.message.content,
                    input_messages=messages,
                    duration_seconds=time.monotonic() - t0,
                )
            except Exception as exc:
                print(
                    f"  [error] {passage.id}/{task_label}: {exc}",
                    file=sys.stderr,
                )
                return TaskResult(
                    passage_id=passage.id,
                    task_label=task_label,
                    model=config.model,
                    response_text=f"[ERROR: {exc}]",
                    input_messages=messages,
                    duration_seconds=time.monotonic() - t0,
                )

    lang_filter = (
        {ln.lower().replace(" ", "_") for ln in config.languages}
        if config.languages
        else set()
    )

    coroutines = []
    for passage in passages:
        if lang_filter:
            passage_key = passage.language.lower().replace(" ", "_")
            if passage_key not in lang_filter:
                continue
        if config.difficulty and passage.difficulty != config.difficulty:
            continue
        for task_type in passage.task_types:
            if task_type not in config.tasks:
                continue
            for task_label, messages in build_prompts(
                passage, task_type, templates, personas
            ):
                if skip and (passage.id, task_label) in skip:
                    continue
                coroutines.append(run_one(passage, task_label, messages))

    if not coroutines:
        print("No tasks matched the given filters.", file=sys.stderr)
        return [], 0.0

    print(f"Running {len(coroutines)} task(s) against {config.model!r}...")
    wall_start = time.monotonic()
    results = await asyncio.gather(*coroutines)
    total_duration = time.monotonic() - wall_start
    return list(results), total_duration
