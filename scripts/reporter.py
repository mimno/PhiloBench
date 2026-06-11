from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from evaluator import render_checklists
from loader import Passage
from runner import BenchConfig, TaskResult

TASK_DISPLAY: dict[str, str] = {
    "key_term_identification": "Key Terms",
    "contextual_definition": "Context Def.",
    "morphological_analysis": "Morphology",
    "cultural_impact": "Culture",
    "translation": "Translation",
}

TASK_ORDER = [
    "key_term_identification",
    "contextual_definition",
    "morphological_analysis",
    "cultural_impact",
    "translation",
]


def _model_slug(model: str) -> str:
    return re.sub(r"[^\w.-]", "_", model)


def _fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s"


def _find_latest_json(model: str, results_dir: Path) -> Path | None:
    slug = _model_slug(model)
    candidates = sorted((results_dir / "by_model").glob(f"{slug}_*.json"))
    return candidates[-1] if candidates else None


def find_latest_json(model: str, results_dir: Path) -> Path | None:
    """Public alias for _find_latest_json."""
    return _find_latest_json(model, results_dir)


def _timing_section(results: list[TaskResult], total_duration: float) -> list[str]:
    """Build Markdown lines for the timing summary section."""
    timed = [r for r in results if r.duration_seconds > 0]
    if not timed:
        return []

    lines: list[str] = ["## Timing Summary", ""]
    lines += [
        f"**Total run time:** {_fmt_duration(total_duration)}  ",
        f"**Tasks completed:** {len(timed)}  ",
        f"**Average per task:** {_fmt_duration(sum(r.duration_seconds for r in timed) / len(timed))}  ",
        f"**Fastest task:** {_fmt_duration(min(r.duration_seconds for r in timed))}  ",
        f"**Slowest task:** {_fmt_duration(max(r.duration_seconds for r in timed))}",
        "",
    ]

    # By language
    by_lang: dict[str, list[float]] = defaultdict(list)
    # passage_id prefix maps to language — derive from result passage_id prefix
    lang_map = {
        "akk": "Akkadian",
        "zhc": "Classical Chinese",
        "grk": "Ancient Greek",
        "lat": "Latin",
        "nah": "Nahuatl",
        "non": "Old Norse",
        "san": "Sanskrit",
    }
    for r in timed:
        prefix = r.passage_id[:3]
        lang = lang_map.get(prefix, r.passage_id)
        by_lang[lang].append(r.duration_seconds)

    if by_lang:
        lines += ["**By language:**", ""]
        lines.append("| Language | Tasks | Avg | Min | Max |")
        lines.append("|----------|-------|-----|-----|-----|")
        for lang in sorted(by_lang):
            durs = by_lang[lang]
            lines.append(
                f"| {lang} | {len(durs)} "
                f"| {_fmt_duration(sum(durs)/len(durs))} "
                f"| {_fmt_duration(min(durs))} "
                f"| {_fmt_duration(max(durs))} |"
            )
        lines.append("")

    # By task type
    by_task: dict[str, list[float]] = defaultdict(list)
    for r in timed:
        task_base = r.task_label.split(":")[0]
        by_task[task_base].append(r.duration_seconds)

    if by_task:
        lines += ["**By task type:**", ""]
        lines.append("| Task | Tasks | Avg | Min | Max |")
        lines.append("|------|-------|-----|-----|-----|")
        for task in TASK_ORDER:
            if task not in by_task:
                continue
            durs = by_task[task]
            lines.append(
                f"| {TASK_DISPLAY.get(task, task)} | {len(durs)} "
                f"| {_fmt_duration(sum(durs)/len(durs))} "
                f"| {_fmt_duration(min(durs))} "
                f"| {_fmt_duration(max(durs))} |"
            )
        lines.append("")

    lines += ["---", ""]
    return lines


def write_model_report(
    results: list[TaskResult],
    passages_by_id: dict[str, Passage],
    config: BenchConfig,
    output_dir: Path,
    total_duration: float = 0.0,
) -> tuple[Path, Path]:
    """Write per-model .md report and .json data file. Returns (md_path, json_path)."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = _model_slug(config.model)
    by_model_dir = output_dir / "by_model"
    by_model_dir.mkdir(parents=True, exist_ok=True)

    # Raw JSON for comparison tool
    json_path = by_model_dir / f"{slug}_{timestamp}.json"
    json_data = {
        "model": config.model,
        "timestamp": timestamp,
        "total_duration_seconds": round(total_duration, 2),
        "results": [
            {
                "passage_id": r.passage_id,
                "task_label": r.task_label,
                "response_text": r.response_text,
                "duration_seconds": round(r.duration_seconds, 2),
                "input_messages": r.input_messages,
            }
            for r in results
        ],
    }
    json_path.write_text(
        json.dumps(json_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Index results
    completed: set[tuple[str, str]] = set()
    for r in results:
        task_base = r.task_label.split(":")[0]
        completed.add((r.passage_id, task_base))

    result_by_label: dict[str, dict[str, TaskResult]] = {}
    for r in results:
        result_by_label.setdefault(r.passage_id, {})[r.task_label] = r

    lines: list[str] = []

    # Header
    lines += [
        f"# PhiloBench Results: `{config.model}`",
        "",
        f"**Run date:** {timestamp}  ",
        f"**Model:** `{config.model}`  ",
        f"**Passages evaluated:** {len(passages_by_id)}  ",
        f"**Total run time:** {_fmt_duration(total_duration)}",
        "",
        "---",
        "",
    ]

    # Coverage summary table
    lines.append("## Coverage Summary")
    lines.append("")
    header_cells = ["Passage", "Language", "Difficulty"] + [
        TASK_DISPLAY[t] for t in TASK_ORDER
    ]
    lines.append("| " + " | ".join(header_cells) + " |")
    sep_cells = ["---"] * len(header_cells)
    lines.append("| " + " | ".join(sep_cells) + " |")

    for pid, passage in sorted(passages_by_id.items()):
        task_cells = [
            "✓" if (pid, t) in completed else "—" for t in TASK_ORDER
        ]
        row = (
            f"| {pid} | {passage.language} | {passage.difficulty} | "
            + " | ".join(task_cells)
            + " |"
        )
        lines.append(row)

    lines += ["", "---", ""]

    # Timing summary
    lines += _timing_section(results, total_duration)

    # Per-passage sections
    for pid, passage in sorted(passages_by_id.items()):
        s = passage.source
        source_display = f"{s.author}, *{s.work}*, {s.section}"
        lines += [
            f"## {passage.language}: {source_display} — `{pid}`",
            "",
            f"> {passage.text.strip()}",
            "",
        ]
        if passage.romanization:
            lines += [f"> *{passage.romanization}*", ""]
        lines += [
            f"*{s.author} | {s.work} | {s.section} | {s.date_range}"
            f" | Genre: {s.genre} | Difficulty: {passage.difficulty}*",
            "",
        ]

        p_results = result_by_label.get(pid, {})

        for task_type in TASK_ORDER:
            if task_type not in passage.task_types:
                continue

            task_display = TASK_DISPLAY.get(task_type, task_type)
            lines += [f"### Task: {task_display}", ""]

            if task_type == "contextual_definition":
                for kt in passage.reference_annotations.key_terms:
                    label = f"contextual_definition:{kt.term}"
                    result = p_results.get(label)
                    lines += [
                        f"**Term: *{kt.term}* (lemma: *{kt.lemma}*)**",
                        "",
                    ]
                    if result:
                        dur = f" *({_fmt_duration(result.duration_seconds)})*" if result.duration_seconds else ""
                        lines += [f"**Model response:**{dur}", "", result.response_text.strip(), ""]
                    else:
                        lines += ["*[Not run]*", ""]
                checklist = render_checklists(passage, task_type)
                if checklist:
                    lines += [checklist, ""]
            else:
                result = p_results.get(task_type)
                if result:
                    dur = f" *({_fmt_duration(result.duration_seconds)})*" if result.duration_seconds else ""
                    lines += [f"**Model response:**{dur}", "", result.response_text.strip(), ""]
                else:
                    lines += ["*[Not run]*", ""]
                checklist = render_checklists(passage, task_type)
                if checklist:
                    lines += [checklist, ""]

            lines += ["---", ""]

        lines.append("")

    md_content = "\n".join(lines)
    md_path = by_model_dir / f"{slug}_{timestamp}.md"
    md_path.write_text(md_content, encoding="utf-8")

    return md_path, json_path


def write_comparison(model_names: list[str], output_dir: Path) -> Path:
    """
    Generate a cross-model comparison Markdown from the most recent JSON results
    for each named model.
    """
    comparisons_dir = output_dir / "comparisons"
    comparisons_dir.mkdir(parents=True, exist_ok=True)

    model_data: dict[str, dict] = {}
    for model in model_names:
        json_path = _find_latest_json(model, output_dir)
        if json_path is None:
            print(f"Warning: no results found for model {model!r}, skipping.")
            continue
        with open(json_path, encoding="utf-8") as f:
            model_data[model] = json.load(f)

    if len(model_data) < 2:
        raise ValueError(
            f"Need results for at least 2 models; found: {list(model_data)}"
        )

    # Index: model -> passage_id -> task_base -> [(response_text, duration), ...]
    result_map: dict[str, dict[str, dict[str, list[tuple[str, float]]]]] = {}
    all_passage_tasks: dict[str, set[str]] = {}

    for model, data in model_data.items():
        result_map[model] = {}
        for r in data["results"]:
            pid: str = r["passage_id"]
            task_base = r["task_label"].split(":")[0]
            dur = r.get("duration_seconds", 0.0)
            result_map[model].setdefault(pid, {}).setdefault(task_base, []).append(
                (r["response_text"], dur)
            )
            all_passage_tasks.setdefault(pid, set()).add(task_base)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    lines: list[str] = [
        "# PhiloBench Cross-Model Comparison",
        "",
        f"**Generated:** {timestamp}  ",
        f"**Models compared:** {' | '.join(f'`{m}`' for m in model_data)}",
        "",
        "---",
        "",
    ]

    # Timing comparison table
    has_timing = any(
        data.get("total_duration_seconds", 0) > 0
        for data in model_data.values()
    )
    if has_timing:
        lines += ["## Timing Comparison", ""]
        header = "| Metric | " + " | ".join(f"`{m}`" for m in model_data) + " |"
        sep = "| --- | " + " | ".join("---" for _ in model_data) + " |"
        lines += [header, sep]

        totals = {m: d.get("total_duration_seconds", 0.0) for m, d in model_data.items()}
        task_counts = {m: len(d["results"]) for m, d in model_data.items()}
        all_durs = {
            m: [r.get("duration_seconds", 0.0) for r in d["results"] if r.get("duration_seconds", 0.0) > 0]
            for m, d in model_data.items()
        }

        def _row(label: str, values: list[str]) -> str:
            return "| " + label + " | " + " | ".join(values) + " |"

        lines.append(_row("Total run time", [_fmt_duration(totals[m]) for m in model_data]))
        lines.append(_row("Tasks completed", [str(task_counts[m]) for m in model_data]))
        lines.append(_row(
            "Avg per task",
            [_fmt_duration(sum(all_durs[m]) / len(all_durs[m])) if all_durs[m] else "—" for m in model_data]
        ))
        lines.append(_row(
            "Fastest task",
            [_fmt_duration(min(all_durs[m])) if all_durs[m] else "—" for m in model_data]
        ))
        lines.append(_row(
            "Slowest task",
            [_fmt_duration(max(all_durs[m])) if all_durs[m] else "—" for m in model_data]
        ))

        # Speed ratio row
        if len(model_data) == 2:
            models = list(model_data)
            t0, t1 = totals[models[0]], totals[models[1]]
            if t0 > 0 and t1 > 0:
                ratio0 = f"{t0/t1:.1f}× slower" if t0 > t1 else "baseline"
                ratio1 = f"{t1/t0:.1f}× slower" if t1 > t0 else "baseline"
                lines.append(_row("Relative speed", [ratio0, ratio1]))

        lines += ["", "---", ""]

        # Per-language timing comparison
        lang_map = {
            "akk": "Akkadian",
            "zhc": "Classical Chinese",
            "grk": "Ancient Greek",
            "lat": "Latin",
            "nah": "Nahuatl",
            "non": "Old Norse",
            "san": "Sanskrit",
        }
        by_lang: dict[str, dict[str, list[float]]] = {m: defaultdict(list) for m in model_data}
        for model, data in model_data.items():
            for r in data["results"]:
                dur = r.get("duration_seconds", 0.0)
                if dur > 0:
                    prefix = r["passage_id"][:3]
                    lang = lang_map.get(prefix, r["passage_id"])
                    by_lang[model][lang].append(dur)

        all_langs = sorted({lang for m in by_lang for lang in by_lang[m]})
        if all_langs:
            lines += ["**Average time by language:**", ""]
            header = "| Language | " + " | ".join(f"`{m}`" for m in model_data) + " |"
            sep = "| --- | " + " | ".join("---" for _ in model_data) + " |"
            lines += [header, sep]
            for lang in all_langs:
                vals = []
                for m in model_data:
                    durs = by_lang[m].get(lang, [])
                    vals.append(_fmt_duration(sum(durs) / len(durs)) if durs else "—")
                lines.append("| " + lang + " | " + " | ".join(vals) + " |")
            lines += ["", "---", ""]

    # Side-by-side responses
    for pid in sorted(all_passage_tasks):
        for task_type in TASK_ORDER:
            if task_type not in all_passage_tasks[pid]:
                continue

            task_display = TASK_DISPLAY.get(task_type, task_type)
            lines += [f"## `{pid}` — {task_display}", ""]

            for model in model_data:
                entries = result_map.get(model, {}).get(pid, {}).get(task_type, [])
                lines += [f"### `{model}`", ""]
                if entries:
                    parts = []
                    for text, dur in entries:
                        timing = f"*({_fmt_duration(dur)})* " if dur else ""
                        parts.append(f"{timing}{text.strip()}")
                    lines += ["\n\n---\n\n".join(parts), ""]
                else:
                    lines += ["*[Not run]*", ""]

            lines += ["---", ""]

    out_path = comparisons_dir / f"{timestamp}_comparison.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
