from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

LANGUAGE_FAMILIES: dict[str, str] = {
    "Latin": "classical_mediterranean",
    "Classical Chinese": "sinological",
    "Akkadian": "assyriology",
    "Nahuatl": "mesoamerican",
    "Sanskrit": "indological",
    "Ancient Greek": "classical_mediterranean",
    "Old Norse": "old_norse",
}

VALID_TASK_TYPES: set[str] = {
    "key_term_identification",
    "contextual_definition",
    "morphological_analysis",
    "cultural_impact",
    "translation",
}

VALID_DIFFICULTIES: set[str] = {"beginner", "intermediate", "advanced", "specialist"}


@dataclass
class Source:
    author: str
    work: str
    section: str
    date_range: str
    genre: str


@dataclass
class KeyTerm:
    term: str
    lemma: str
    definition: str
    cultural_significance: str


@dataclass
class MorphNote:
    form: str
    analysis: str


@dataclass
class CulturalImpact:
    summary: str
    themes: list[str]
    connections: list[str]


@dataclass
class ReferenceAnnotations:
    key_terms: list[KeyTerm] = field(default_factory=list)
    morphological_notes: list[MorphNote] = field(default_factory=list)
    cultural_impact: Optional[CulturalImpact] = None
    translation_reference: Optional[str] = None
    translation_checklist: list[str] = field(default_factory=list)


@dataclass
class Passage:
    id: str
    language: str
    script: str
    source: Source
    text: str
    difficulty: str
    task_types: list[str]
    reference_annotations: ReferenceAnnotations
    romanization: Optional[str] = None
    english_gloss: Optional[str] = None


def _parse_source(d: dict) -> Source:
    return Source(
        author=str(d.get("author", "")),
        work=str(d.get("work", "")),
        section=str(d.get("section", "")),
        date_range=str(d.get("date_range", "")),
        genre=str(d.get("genre", "")),
    )


def _parse_key_term(d: dict) -> KeyTerm:
    return KeyTerm(
        term=str(d["term"]),
        lemma=str(d.get("lemma", d["term"])),
        definition=str(d.get("definition", "")),
        cultural_significance=str(d.get("cultural_significance", "")),
    )


def _parse_morph_note(d: dict) -> MorphNote:
    return MorphNote(
        form=str(d["form"]),
        analysis=str(d.get("analysis", "")),
    )


def _parse_cultural_impact(d: dict) -> CulturalImpact:
    return CulturalImpact(
        summary=str(d.get("summary", "")),
        themes=list(d.get("themes", [])),
        connections=list(d.get("connections", [])),
    )


def _parse_reference_annotations(d: dict) -> ReferenceAnnotations:
    return ReferenceAnnotations(
        key_terms=[_parse_key_term(k) for k in d.get("key_terms", [])],
        morphological_notes=[_parse_morph_note(m) for m in d.get("morphological_notes", [])],
        cultural_impact=(
            _parse_cultural_impact(d["cultural_impact"]) if "cultural_impact" in d else None
        ),
        translation_reference=d.get("translation_reference"),
        translation_checklist=list(d.get("translation_checklist", [])),
    )


def _parse_passage(d: dict) -> Passage:
    for required in ("id", "language", "text", "task_types"):
        if required not in d:
            raise ValueError(f"Passage {d.get('id', '?')} missing required field: {required!r}")
    task_types: list[str] = list(d["task_types"])
    invalid = set(task_types) - VALID_TASK_TYPES
    if invalid:
        raise ValueError(f"Passage {d['id']!r}: unknown task types: {invalid}")
    return Passage(
        id=str(d["id"]),
        language=str(d["language"]),
        script=str(d.get("script", "Unknown")),
        source=_parse_source(d.get("source", {})),
        text=str(d["text"]),
        difficulty=str(d.get("difficulty", "intermediate")),
        task_types=task_types,
        reference_annotations=_parse_reference_annotations(d.get("reference_annotations", {})),
        romanization=d.get("romanization"),
        english_gloss=d.get("english_gloss"),
    )


def load_passages(benchmark_dir: Path) -> list[Passage]:
    passages: list[Passage] = []
    passages_dir = benchmark_dir / "passages"
    if not passages_dir.exists():
        raise FileNotFoundError(f"Passages directory not found: {passages_dir}")
    for yaml_file in sorted(passages_dir.glob("*.yaml")):
        with open(yaml_file, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if not isinstance(data, list):
            raise ValueError(f"{yaml_file}: expected a list of passage objects at top level")
        for raw in data:
            passages.append(_parse_passage(raw))
    return passages


def load_templates(prompts_dir: Path) -> dict:
    path = prompts_dir / "templates.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_personas(prompts_dir: Path) -> dict:
    path = prompts_dir / "personas.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
