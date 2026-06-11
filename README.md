# PhiloBench

A benchmark suite for evaluating local language models on philological tasks across cultural heritage languages. Run any model available through [Ollama](https://ollama.com) against a set of annotated passages and receive a structured Markdown report for qualitative review.

## Languages

| Language | Script | Passages |
|---|---|---|
| Latin | Latin | Cicero, *De Amicitia*; Virgil, *Aeneid* |
| Classical Chinese | Chinese characters (with Pinyin) | Confucius, *Analects*; Du Fu, *Spring View* |
| Akkadian | Cuneiform (transliteration) | *Code of Hammurabi* prologue; *Epic of Gilgamesh* |
| Nahuatl | Latin script | *Cantares Mexicanos*; Sahagún, *Florentine Codex* Book VI |
| Sanskrit | Devanagari (IAST transliteration) | *Bhagavad Gītā* 2.47; *Rig Veda* 1.1.1 |

## Tasks

Each passage is evaluated on five philological task types:

- **Key term identification** — identify significant vocabulary with lemmas and semantic range
- **Contextual definition** — define each key term as used in this specific passage
- **Morphological analysis** — parse inflected forms (case, tense, voice, affixation, etc.)
- **Cultural impact** — situate the passage in its historical and intellectual context
- **Translation** — produce a fluent English translation with a translator's note

## Setup

Requires [Ollama](https://ollama.com) running locally and [uv](https://docs.astral.sh/uv/).

```bash
git clone <repo>
cd PhiloBench
uv sync
```

Pull at least one model in Ollama before running:

```bash
ollama pull llama3.2:3b
```

## Usage

```bash
# Benchmark a model on all passages and tasks
uv run scripts/run_bench.py --model llama3.2:3b

# Limit to one language
uv run scripts/run_bench.py --model gemma4:12b --languages latin

# Limit to specific tasks
uv run scripts/run_bench.py --model gemma4:12b --tasks key_term_identification cultural_impact

# Filter by difficulty (beginner | intermediate | advanced | specialist)
uv run scripts/run_bench.py --model gemma4:12b --difficulty intermediate

# Remote Ollama instance
OLLAMA_HOST=http://192.168.1.10:11434 uv run scripts/run_bench.py --model llama3.2:3b

# Generate a side-by-side comparison of two previously run models
uv run scripts/run_bench.py --compare gemma4:12b llama3.2:3b
```

Full options:

```
--model MODEL         Ollama model name (required unless --compare)
--languages LANG ...  latin, classical_chinese, akkadian, nahuatl, sanskrit
--tasks TASK ...      key_term_identification, contextual_definition,
                      morphological_analysis, cultural_impact, translation
--difficulty LEVEL    beginner, intermediate, advanced, specialist
--host URL            Ollama server URL (default: http://localhost:11434)
--output-dir DIR      Results directory (default: ./results)
--compare MODEL ...   Cross-model comparison from existing result files
--concurrency N       Parallel Ollama requests (default: 3; use 1 for large models)
--timeout SECONDS     Per-request timeout (default: 120)
```

## Output

Each run produces two files in `results/by_model/`:

- **`{model}_{timestamp}.md`** — human-readable report for review and annotation
- **`{model}_{timestamp}.json`** — structured results used by the comparison generator

### Report structure

Reports begin with a coverage summary table showing which passages and tasks were completed, followed by a full section for each passage.

Each task section contains:

1. The **model's verbatim response**
2. A **reference anchor checklist** — Markdown checkboxes derived from scholarly annotations, left for a human annotator to fill in

The checklists vary by task type:

| Task | Checklist format |
|---|---|
| Key terms | Table: term × identified / lemma correct / significance noted |
| Contextual definition | Bullet list per key term |
| Morphological analysis | Table: form × analysis correct |
| Cultural impact | Bullet list of expected themes and intertextual connections |
| Translation | Bullet list of key rendering decisions + reference translation |

**No numeric scores are generated.** The design prioritizes side-by-side comparability: a reviewer reads the model responses against the reference anchors and fills in the checkboxes. The comparison report (`results/comparisons/`) places responses from multiple models under shared checklists.

## Benchmark data

Passage files are in `benchmark/passages/` (one YAML file per language). Each passage includes:

```yaml
- id: lat_001
  language: Latin
  source: { author, work, section, date_range, genre }
  text: "..."
  difficulty: intermediate   # beginner | intermediate | advanced | specialist
  task_types: [key_term_identification, contextual_definition, ...]
  reference_annotations:
    key_terms:
      - { term, lemma, definition, cultural_significance }
    morphological_notes:
      - { form, analysis }
    cultural_impact:
      { summary, themes, connections }
    translation_reference: "..."
    translation_checklist: [...]
```

To add passages, append entries to the relevant YAML file and run the benchmark again.

## Prompts and personas

`prompts/templates.yaml` contains the five task prompt templates. `prompts/personas.yaml` defines a scholar persona for each language family (classical Mediterranean, sinological, assyriology, Mesoamerican, indological) used as the system prompt for every request.

Both files can be edited to refine prompt behavior without touching any Python code.

## Project structure

```
PhiloBench/
├── benchmark/passages/     passage YAML files (one per language)
├── prompts/                prompt templates and scholar personas
├── scripts/
│   ├── run_bench.py        CLI entry point
│   ├── loader.py           YAML loading and validation
│   ├── prompter.py         prompt construction
│   ├── runner.py           async Ollama execution
│   ├── evaluator.py        reference anchor checklist generation
│   └── reporter.py         Markdown report assembly
├── results/
│   ├── by_model/           per-model .md and .json output
│   └── comparisons/        cross-model comparison .md files
└── pyproject.toml
```
