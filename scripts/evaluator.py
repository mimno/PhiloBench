from __future__ import annotations

from loader import Passage


def render_checklists(passage: Passage, task_type: str) -> str:
    """
    Generate reference anchor checklist Markdown for a given passage and task type.
    Returns an empty string if no reference data is available.
    """
    ref = passage.reference_annotations

    if task_type == "key_term_identification":
        if not ref.key_terms:
            return ""
        rows = "\n".join(
            f"| {kt.term} | [ ] | [ ] | [ ] |" for kt in ref.key_terms
        )
        return (
            "**Reference anchor checklist:**\n\n"
            "| Term | Identified | Lemma Correct | Significance Noted |\n"
            "|------|-----------|--------------|-------------------|\n"
            f"{rows}\n\n"
            "*Annotator notes:*\n"
        )

    if task_type == "contextual_definition":
        if not ref.key_terms:
            return ""
        items = "\n".join(
            f"- [ ] Correct contextual definition for **{kt.term}** (lemma: *{kt.lemma}*)"
            for kt in ref.key_terms
        )
        return (
            "**Reference anchor checklist:**\n\n"
            f"{items}\n\n"
            "*Annotator notes:*\n"
        )

    if task_type == "morphological_analysis":
        if not ref.morphological_notes:
            return ""
        rows = "\n".join(
            f"| `{m.form}` | [ ] |" for m in ref.morphological_notes
        )
        return (
            "**Reference anchor checklist:**\n\n"
            "| Form | Analysis Correct |\n"
            "|------|------------------|\n"
            f"{rows}\n\n"
            "*Annotator notes:*\n"
        )

    if task_type == "cultural_impact":
        if not ref.cultural_impact:
            return ""
        ci = ref.cultural_impact
        items: list[str] = []
        for theme in ci.themes:
            items.append(f"- [ ] Engages theme: *{theme}*")
        for conn in ci.connections:
            items.append(f"- [ ] Notes connection: *{conn}*")
        items.append("- [ ] Avoids anachronism and unsupported generalizations")
        items.append("- [ ] Provides historically specific examples (names, periods, works)")
        body = "\n".join(items)
        return (
            "**Reference anchor checklist:**\n\n"
            f"{body}\n\n"
            "*Annotator notes:*\n"
        )

    if task_type == "translation":
        checklist_items = ref.translation_checklist or [
            "Register and tone appropriate to the original",
            "Translator's note addresses key choices or ambiguities",
            "No significant omissions or distortions",
        ]
        body = "\n".join(f"- [ ] {item}" for item in checklist_items)
        ref_block = ""
        if ref.translation_reference:
            ref_block = (
                "**Reference translation:**\n\n"
                f"> {ref.translation_reference}\n\n"
            )
        return (
            f"{ref_block}"
            "**Translation checklist:**\n\n"
            f"{body}\n\n"
            "*Annotator notes:*\n"
        )

    return ""
