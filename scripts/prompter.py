from __future__ import annotations

from loader import LANGUAGE_FAMILIES, Passage


def _source_line(passage: Passage) -> str:
    s = passage.source
    parts = [s.author, f"*{s.work}*"]
    if s.section:
        parts.append(s.section)
    if s.date_range:
        parts.append(s.date_range)
    if s.genre:
        parts.append(f"Genre: {s.genre}")
    return " | ".join(parts)


def _romanization_line(passage: Passage) -> str:
    if passage.romanization:
        return f"\n*Romanization: {passage.romanization}*\n"
    return ""


def build_prompts(
    passage: Passage,
    task_type: str,
    templates: dict,
    personas: dict,
) -> list[tuple[str, list[dict]]]:
    """
    Return a list of (task_label, messages) tuples for the given task type.
    Most tasks return a single tuple; contextual_definition returns one per key term.
    """
    language_family = LANGUAGE_FAMILIES.get(passage.language, "classical_mediterranean")
    persona_text = personas.get(language_family, {}).get("text", "")
    tmpl = templates[task_type]
    source_line = _source_line(passage)
    romanization_line = _romanization_line(passage)

    def make_messages(user_content: str) -> list[dict]:
        return [
            {"role": "system", "content": persona_text},
            {"role": "user", "content": user_content},
        ]

    if task_type == "contextual_definition":
        results: list[tuple[str, list[dict]]] = []
        for kt in passage.reference_annotations.key_terms:
            user_content = tmpl["user"].format(
                language=passage.language,
                text=passage.text,
                source_line=source_line,
                romanization_line=romanization_line,
                target_term=kt.term,
                target_lemma=kt.lemma,
            )
            label = f"contextual_definition:{kt.term}"
            results.append((label, make_messages(user_content)))
        return results

    if task_type == "morphological_analysis":
        forms = passage.reference_annotations.morphological_notes
        forms_list = "\n".join(f"{i + 1}. {m.form}" for i, m in enumerate(forms))
        user_content = tmpl["user"].format(
            language=passage.language,
            text=passage.text,
            source_line=source_line,
            romanization_line=romanization_line,
            target_forms_list=forms_list,
        )
        return [(task_type, make_messages(user_content))]

    user_content = tmpl["user"].format(
        language=passage.language,
        text=passage.text,
        source_line=source_line,
        romanization_line=romanization_line,
    )
    return [(task_type, make_messages(user_content))]
