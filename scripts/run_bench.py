#!/usr/bin/env python3
"""PhiloBench — benchmark local Ollama models on philological tasks.

Usage examples:
  uv run scripts/run_bench.py --model gemma4:12b
  uv run scripts/run_bench.py --model gemma4:12b --languages latin
  uv run scripts/run_bench.py --model gemma4:12b --tasks key_term_identification cultural_impact
  uv run scripts/run_bench.py --model gemma4:12b --difficulty intermediate
  uv run scripts/run_bench.py --compare gemma4:12b llama3.1:latest
  OLLAMA_HOST=http://192.168.1.10:11434 uv run scripts/run_bench.py --model llama3.2:3b
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

# Allow imports from the scripts directory regardless of working directory
sys.path.insert(0, str(Path(__file__).parent))

from loader import (
    VALID_DIFFICULTIES,
    VALID_TASK_TYPES,
    load_passages,
    load_personas,
    load_templates,
)
from reporter import find_latest_json, write_comparison, write_model_report
from runner import BenchConfig, TaskResult, run_all

ROOT = Path(__file__).parent.parent
BENCHMARK_DIR = ROOT / "benchmark"
PROMPTS_DIR = ROOT / "prompts"
DEFAULT_RESULTS_DIR = ROOT / "results"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_bench.py",
        description="Run PhiloBench against a local Ollama model",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--model",
        metavar="MODEL",
        help="Ollama model name (e.g. gemma4:12b, llama3.2:3b)",
    )
    parser.add_argument(
        "--languages",
        nargs="+",
        metavar="LANG",
        help=(
            "Languages to evaluate (default: all). "
            "Use underscores or spaces: latin, classical_chinese, akkadian, nahuatl, sanskrit"
        ),
    )
    parser.add_argument(
        "--tasks",
        nargs="+",
        metavar="TASK",
        choices=sorted(VALID_TASK_TYPES),
        help="Task types to run (default: all)",
    )
    parser.add_argument(
        "--difficulty",
        choices=sorted(VALID_DIFFICULTIES),
        help="Only evaluate passages at this difficulty level",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
        help="Ollama server URL (default: http://localhost:11434 or $OLLAMA_HOST)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_RESULTS_DIR,
        metavar="DIR",
        help="Directory for results output (default: ./results)",
    )
    parser.add_argument(
        "--compare",
        nargs="+",
        metavar="MODEL",
        help=(
            "Generate a cross-model comparison for the named models "
            "(reads their most recent result files)"
        ),
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=3,
        metavar="N",
        help=(
            "Max concurrent Ollama requests (default: 3). "
            "Use 1 for large models with high memory requirements."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        metavar="SECONDS",
        help="Per-request timeout in seconds (default: 120)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "Load the most recent results for this model and skip already-completed tasks. "
            "New results are merged with prior results into a single output file."
        ),
    )
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    output_dir: Path = args.output_dir

    # Comparison mode: read existing results and generate side-by-side report
    if args.compare:
        try:
            out = write_comparison(args.compare, output_dir)
            print(f"Comparison written to: {out}")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        return

    if not args.model:
        parser.error("--model is required unless using --compare")

    # Load benchmark data
    passages = load_passages(BENCHMARK_DIR)
    templates = load_templates(PROMPTS_DIR)
    personas = load_personas(PROMPTS_DIR)

    config = BenchConfig(
        model=args.model,
        languages=list(args.languages or []),
        tasks=list(args.tasks or VALID_TASK_TYPES),
        difficulty=args.difficulty,
        host=args.host,
        concurrency=args.concurrency,
        timeout=args.timeout,
        output_dir=str(output_dir),
    )

    # --resume: load prior results, skip already-completed (passage_id, task_label) pairs
    prior_results: list[TaskResult] = []
    prior_duration: float = 0.0
    skip: set[tuple[str, str]] = set()

    if args.resume:
        prev_json = find_latest_json(config.model, output_dir)
        if prev_json:
            with open(prev_json, encoding="utf-8") as f:
                prev_data = json.load(f)
            prior_results = [
                TaskResult(
                    passage_id=r["passage_id"],
                    task_label=r["task_label"],
                    model=config.model,
                    response_text=r["response_text"],
                    input_messages=r.get("input_messages", []),
                    duration_seconds=r.get("duration_seconds", 0.0),
                )
                for r in prev_data["results"]
            ]
            prior_duration = prev_data.get("total_duration_seconds", 0.0)
            skip = {(r.passage_id, r.task_label) for r in prior_results}
            print(
                f"Resume: {len(prior_results)} prior result(s) loaded from {prev_json.name}, "
                f"{len(skip)} task(s) will be skipped."
            )
        else:
            print(f"Resume: no prior results found for {config.model!r}, running all tasks.")

    new_results, new_duration = asyncio.run(
        run_all(passages, config, templates, personas, skip=skip)
    )

    # Merge: prior results first, new results appended; new ones take precedence on overlap
    all_results = prior_results + new_results
    total_duration = prior_duration + new_duration

    if not all_results:
        print("No results produced — check your filters and model name.", file=sys.stderr)
        sys.exit(1)

    passages_by_id = {p.id: p for p in passages}
    run_passage_ids = {r.passage_id for r in all_results}
    run_passages = {pid: passages_by_id[pid] for pid in run_passage_ids if pid in passages_by_id}

    md_path, json_path = write_model_report(all_results, run_passages, config, output_dir, total_duration)
    print(f"Report:      {md_path}")
    print(f"Raw results: {json_path}")


if __name__ == "__main__":
    main()
