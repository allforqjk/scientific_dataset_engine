import os
import json
from string import Template
from src.llm.Qwen3Client import QwenClient


def enhance_property_and_extract_dataset(
    merged_table_data,
    table_with_related_segments
):
    """
    Strengthen property semantics and extract standardized datasets
    from merged table structures.
    """
    client = QwenClient()

    # table_id -> enhanced segment data
    table_id_to_enhanced = {}
    for table in table_with_related_segments:
        table_id = table.get("id", "")
        if table_id:
            table_id_to_enhanced[str(table_id)] = table

    results = []

    for merged_table in merged_table_data.get("merged_tables", []):
        table_id = merged_table.get("table_id", "")
        table_id_str = str(table_id)

        table_caption = merged_table.get("table_caption", "")
        table_header = merged_table.get("table_header", [])
        table_data_preview = merged_table.get("table_data", [])[:2]

        # -------- extract paper context --------
        enhanced_segment = table_id_to_enhanced.get(table_id_str, {})

        tag_to_content = {}
        for candidate_paragraph in enhanced_segment.get(
            "candidate_experiment_setting_paragraphs", []
        ):
            tag = candidate_paragraph.get("tag", "")
            content = candidate_paragraph.get("content", "")
            if tag and content:
                tag_to_content[tag] = content

        identified_paragraphs = []
        for identified_tag in enhanced_segment.get(
            "identified_experiment_setting_paragraph_tags", []
        ):
            if identified_tag in tag_to_content:
                identified_paragraphs.append(tag_to_content[identified_tag])

        paper_context = "\n".join(identified_paragraphs)

        # -------- build prompt --------
        prompt = user_prompt_for_dataset_split.substitute(
            table_caption=table_caption,
            paper_context=paper_context,
            table_header_json=json.dumps(
                table_header, ensure_ascii=False, indent=2
            ),
            table_data_preview_json=json.dumps(
                table_data_preview, ensure_ascii=False, indent=2
            )
        )

        response_text = client.simple_chat(
            system_prompt=system_prompt_for_dataset_split,
            user_message=prompt,
        )

        response_json = json.loads(response_text)

        results.append({
            "table_id": table_id_str,
            "enhanced_dataset_extracted": response_json
        })

    return results


# =========================
# Prompt definitions
# =========================

system_prompt_for_dataset_split = """
You are a scientific data structuring expert. Your task is to decompose a single experimental table into multiple standardized dataset entries, where each entry corresponds to exactly one experimentally measured physical property (expt_property). 

The input includes the table caption, paper context, and a list of column metadata. You must:
- Exclude literature-derived or computed columns.
- Identify global variables (e.g., 'system') and fixed experimental constraints (e.g., pressure).
- For every valid experimental property column, create one dataset entry that pairs it with ALL other non-global, non-constraint, non-excluded columns as its independent variables.

Crucially: if the table contains N valid experimental properties, you must output N dataset entries — each with the SAME set of variables but a DIFFERENT expt_property.
"""

user_prompt_for_dataset_split = Template('''
Given:

- Table Caption: $table_caption
- Paper Context: $paper_context
- Table Headers: a JSON list of column objects with keys
  (name, unit, source, description)
$table_header_json
- Table Data Preview: first 2 rows of the table
$table_data_preview_json

Your task is to extract structured experimental datasets from the table.
This task must follow strict scientific provenance and consistency rules.

────────────────────────────────────
CORE PRINCIPLES (MUST FOLLOW)
────────────────────────────────────

A. Provenance
- Never guess.
- Never infer from common practice.
- Never summarize table values into conditions.
- Only use explicitly stated information.

B. Role exclusivity
- A quantity may appear in ONE role only.
- header ∩ constraint = ∅
- variable ∩ constraint = ∅
- variable ∩ expt_property = ∅

C. Dataset meaning
- Each dataset represents a true experimental relationship:
  independent variables → directly measured experimental property

────────────────────────────────────
STEP 1 — FILTER TABLE COLUMNS
────────────────────────────────────

Remove any table column that satisfies ANY of the following:

- source == "lit"
- name or description indicates:
  calculated, derived, fitted, estimated
  excess, deviation, departure
  molar quantities derived from other properties
  model, theoretical, predicted parameters

Examples to REMOVE:
- κS, α, VE, κE, uD, ΔLf
- r, b, b′, Y, S (model parameters)

Only columns that are either:
- experimental conditions, or
- directly measured quantities
may remain.

────────────────────────────────────
STEP 2 — BUILD HEADER
────────────────────────────────────

- The header must contain ONLY remaining table columns.
- Each header name must be unique.
- Each description must be a neutral semantic explanation of the column.
- Do NOT infer:
  - measurement method
  - experimental vs calculated status
  - physical interpretation beyond the column meaning
- Do NOT fabricate explanations.

────────────────────────────────────
STEP 3 — IDENTIFY GLOBAL VARIABLES
────────────────────────────────────

Global variables describe chemical identity and apply to all rows.

Examples:
- system
- mixture
- compound
- component name

Rules:
- Global variables must come from table headers.
- Global variables must NOT appear in variable, constraint, or dataset.

────────────────────────────────────
STEP 4 — IDENTIFY CONSTRAINTS (TEXT ONLY)
────────────────────────────────────

Extract constraints ONLY from explicit statements in Paper Context.

Valid constraints:
- Fixed experimental conditions stated in text
  (e.g., pressure, atmosphere, instrument model)

Rules:
- NEVER extract constraints from table values or headers.
- NEVER convert a table column into a constraint.
- If a condition is not explicitly stated in text, it MUST NOT appear.

Constraint format:
{
  "name": "...",
  "value": "...",
  "unit": "...",
  "description": "..."
}

────────────────────────────────────
STEP 5 — IDENTIFY EXPERIMENTAL PROPERTIES
────────────────────────────────────

A column is a valid experimental property IF AND ONLY IF:

- It is directly measured by an instrument
- It is NOT computed from other quantities
- It is NOT a model or excess quantity

Valid examples:
- density (ρ)
- ultrasonic speed (u)
- viscosity (η)
- refractive index (n)
- conductivity (σ)

────────────────────────────────────
STEP 6 — IDENTIFY VARIABLES (INDEPENDENT ONLY)
────────────────────────────────────

A column may be a variable IF AND ONLY IF:

- It is NOT global
- It is NOT a constraint
- It is NOT an experimental property
- It is NOT a physical property itself
- It represents an experimental condition or composition
- It can influence the experimental property

Valid examples:
- temperature (T), when varied
- pressure, when varied
- composition (x1, x2, φ1, concentration)

Invalid as variables:
- any physical property
- any calculated or excess quantity

────────────────────────────────────
STEP 7 — CONSTRUCT DATASETS
────────────────────────────────────

- Create ONE dataset entry per experimental property.
- All dataset entries share the SAME variable list.
- If no experimental properties exist, dataset MUST be empty.

Dataset format:
{
  "variable": [{"name": "..."}],
  "expt_property": {"name": "..."}
}

────────────────────────────────────
STEP 8 — FINAL VALIDATION (MANDATORY)
────────────────────────────────────

Before output, verify ALL of the following:

- No calculated, excess, or model quantity appears in dataset
- header ∩ constraint = ∅
- variable ∩ constraint = ∅
- variable ∩ expt_property = ∅
- No name appears in more than one role
- Dataset may be empty and this is valid

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────

Output ONLY the following JSON structure:

{
  "header": [
    {"name": "...", "description": "..."}
  ],
  "global_variable": [
    {"name": "...", "description": "..."}
  ],
  "constraint": [
    {"name": "...", "value": "...", "unit": "...", "description": "..."}
  ],
  "dataset": [
    {
      "variable": [
        {"name": "...",}
      ],
      "expt_property": {
        "name": "...",
      }
    }
  ]
}

Rules:
- Output pure JSON only.
- No markdown.
- No explanation.
- No comments.
''')
