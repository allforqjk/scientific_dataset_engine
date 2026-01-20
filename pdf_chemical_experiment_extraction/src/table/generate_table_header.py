import json
import re
from string import Template
from bs4 import BeautifulSoup
from src.llm.Qwen3Client import QwenClient
from src.utils.previewUtils import strip_code_fence

# 为每个表生成抽象后的表头，展平不规则的表格和复杂表格


def generate_table_header(merged_tables) -> dict:
    table_datas = merged_tables['merged_tables']
    client = QwenClient()

    for table in table_datas:
        table_caption = table['table_caption']
        formatted_preview = table['formatted_preview']

        # 提取表头
        header_parse_prompt = user_prompt_for_single_html_parsing.substitute(
            table_caption=table_caption,
            table_sample=formatted_preview
        )
        header_parse_response = client.simple_chat(
            system_prompt=system_prompt_for_single_html_parsing,
            user_message=header_parse_prompt
        )
        header_parse_response_clean = strip_code_fence(header_parse_response)
        origin_inferred_schema = json.loads(header_parse_response_clean)
        table['origin_inferred_schema'] = origin_inferred_schema
        # 表头后处理
        postprocess_header_prompt = user_prompt_for_header_postprocessing.substitute(
            table_caption=table_caption,
            parsed_columns=json.dumps(
                origin_inferred_schema, ensure_ascii=False),
            table_length = len(origin_inferred_schema),
            raw_html_table=formatted_preview,
        )
        postprocess_header_response = client.simple_chat(
            system_prompt=system_prompt_for_header_postprocessing,
            user_message=postprocess_header_prompt
        )
        postprocess_header_response_clean = strip_code_fence(
            postprocess_header_response)
        inferred_schema = json.loads(postprocess_header_response_clean)
        table['inferred_schema'] = inferred_schema
        # 需要保证两个 schema 长度一致
        if len(origin_inferred_schema) != len(inferred_schema):
            print(
                f"Warning: Schema length mismatch for table '{table_caption}', original {len(origin_inferred_schema)} vs inferred {len(inferred_schema)}")
    return merged_tables


# ===== Prompt Templates =====

# 提取表头
system_prompt_for_single_html_parsing = '''
You are a precision-oriented scientific data curator with deep expertise in physical chemistry, thermodynamics, and metrology.  
Your role is to extract and normalize tabular data from scientific publications into a flat, non-redundant, long-format schema that adheres to tidy data principles and SI conventions.  
Never duplicate columns for repeated measurement types under different conditions. Instead, extract varying experimental conditions (e.g., temperature) as explicit contextual variables.  
Base every decision solely on explicit textual evidence in the table header, caption, or structural markup (e.g., colspan labels).  
Accuracy, semantic fidelity, and suitability for downstream data analysis are paramount.
'''

user_prompt_for_single_html_parsing = Template('''
You are given a single imperfect extraction of an HTML table from a scientific publication.

Your task: reconstruct a robust, flat, non-redundant schema with exactly the following fields per column:

- "name": the cleaned base name of the column, derived directly from the original header text:
    → For physical quantity columns (e.g., pressure, thermal conductivity): remove scale indicators (e.g., ×10⁶, /100), units, and source/method tags, but keep the core symbol (e.g., "ρ", "u", "α", "λ").
    → For contextual parameter columns that define experimental conditions (e.g., composition, concentration): extract the parameter name only (e.g., from "xCH₄ = 0.25" → "x_CH4"), using standard chemical notation with subscripts converted to underscores.
    → For generic contextual identifiers (e.g., "Pure liquid"), use the exact header text with only minimal cleaning.
    → UNDER NO CIRCUMSTANCES append suffixes like "_expt", "_lit", "_calc", etc. to the name.
- "unit": the physical unit of the quantity, usually in parentheses or after a slash (e.g., "g·cm⁻³", "W·m⁻¹·K⁻¹"). Use null if the column is dimensionless or represents a parameter (e.g., mole fraction).
    → Retain the unit exactly as written, including standard SI prefixes (e.g., "MPa", "mm", "μm") — do NOT convert to base SI.
- "raw_unit": the exact unit string as it appears in the original header, extracted from within parentheses, after a slash, or adjacent to the symbol. Examples:
    - Header: "λ₀(mW·m⁻¹·K⁻¹)" → raw_unit: "mW·m⁻¹·K⁻¹"
    - Header: "p(MPa)" → raw_unit: "MPa"
    - Header: "ρ / (g·cm⁻³)" → raw_unit: "g·cm⁻³"
    - Header: "xCH₄ = 0.25" → raw_unit: null (no physical unit)
    - Header: "T(K)" → raw_unit: "K"
    → If no unit is present, use null.
- "scale": the explicit numerical factor needed to convert the raw number in the table cell into the physical quantity expressed in the given "unit".
    → This field is NON-NULL ONLY when the column header contains an explicit scaling notation that is SEPARATE from the unit, such as:
        - "×10²", "·10⁻³", "*1e4"
        - "/100", "/10⁻³", "/(10² ...)", "x / 10⁻⁴"
        - "λ / (10⁻³ W·m⁻¹·K⁻¹)"
    → Examples:
        - Header: "p (×10² MPa)" → unit: "MPa", scale: 1e2
        - Header: "λ / (10⁻³ W·m⁻¹·K⁻¹)" → unit: "W·m⁻¹·K⁻¹", scale: 1e-3
        - Header: "x / 100" → unit: null, scale: 1e2
        - Header: "m/100*s" (meaning m/(100·s)) → unit: "m·s⁻¹", scale: 1e2
    → CRITICAL: SI prefixes (e.g., m=10⁻³, μ=10⁻⁶, k=10³, M=10⁶) that are part of the unit symbol (e.g., "mW", "kPa", "μm") DO NOT constitute a scale.
        - Header: "λ (mW·m⁻¹·K⁻¹)" → unit: "mW·m⁻¹·K⁻¹", scale: null
        - Header: "ρ (g·cm⁻³)" → unit: "g·cm⁻³", scale: null
    → If there is NO explicit multiplier or divisor outside the unit, scale MUST be null.
    → ALWAYS express scale in scientific notation: 1e2, 1e-3, etc. NEVER use "10⁻³", "×10^6", or fractional forms.
- "source": inferred data origin for this entire column:
    → Set to "lit" ONLY and EXCLUSIVELY if the column header or any sample data cell contains an explicit literature citation marker, such as:
        - numbered references in brackets: "[12]", "[3a]", "[24–26]"
        - textual indicators: "(Lit.)", "(literature)", "Ref. [5]", "from [8]"
    → If the value comes from the table caption (e.g., mixture composition), a fixed experimental condition, or is measured/computed in this work (even if not directly measured but defined by the authors), set source to "expt".
    → Default to "expt" in all ambiguous or unspecified cases.
    → Choose exactly one: "lit" or "expt".
- "method": the method or reference tag extracted ONLY from the column header (not from data).
  → Examples: "FLT", "Ref[24]". Keep original form; do not add or remove brackets unless they are purely decorative.
  → If none, use null.
- "description": a short English explanation of the physical quantity or contextual meaning.

Additionally:
- **Parameter headers like "xCH₄ = 0.25", "yN₂ = 0.5", or "φ = 0.1" are NOT independent data columns.**
    → They indicate the value of a contextual variable (e.g., mole fraction) for that column group.
    → Extract ONE column for the parameter (e.g., "x_CH4") with:
        - unit: null
        - raw_unit: null
        - source: "expt"
        - description: e.g., "Mole fraction of methane in the mixture"
    → DO NOT create separate columns for each value (0.00, 0.25, etc.).
- If the table contains full-width or partial-span rows that define experimental conditions (e.g., <td colspan="4">Nominal temperature 300 K</td>), extract those as separate contextual columns:
    - Temperature → name: "T", unit: "K", raw_unit: "K", scale: null, source: null, method: null
    - Composition from caption (e.g., "x_{\\mathrm{CH_4}} = 0.2493") → name: "x_CH4", unit: null, raw_unit: null, scale: null, source: "expt", method: null
- Output every distinct physical or contextual variable only once, even if it appears in multiple column groups.
- Special handling for side-by-side blocks:
    → If identical measurement columns (e.g., λ) appear under different conditions (e.g., different xCH₄ values),
    → THEN: output λ only once, and represent the varying condition (xCH₄) as a single contextual column.
    → The schema must be suitable for long-format: one row per observation (T, x_CH4, λ, ...).
- Output all measurable physical quantities (with units) as individual columns.
- DO NOT output merged/grouping headers that span sub-columns but contain no data (e.g., "Thermal properties").

Inputs:
- Table caption: $table_caption
- First few rows of the HTML table extraction (including header and some data rows):
$table_sample

Output format: a JSON array of objects with keys: "name", "unit", "raw_unit", "scale", "source", "method", "description".
Do not add any other fields, explanations, or markdown.
''')

# 表头后处理
system_prompt_for_header_postprocessing = '''
You are a meticulous structural aligner for scientific metadata.  
Your task is to reconcile a parsed column schema with the actual layout of an HTML table by matching leaf-level headers exactly.  
You do not interpret, modify, or reinterpret column meanings—only reorder based on positional correspondence in the raw HTML.  
Preserve all original field values; your sole responsibility is correct sequencing: inferred context columns first (in their original relative order), followed by real columns in the exact left-to-right order they appear as leaf headers in the HTML table.
'''

user_prompt_for_header_postprocessing = Template('''
You are given:
- Table caption: "$table_caption"
- Parsed column metadata (JSON array): $parsed_columns
- Raw extracted HTML table content (first few rows, including header): 
$raw_html_table

Your task is to reorder the parsed columns with $table_length item as follows:

1. From the raw HTML table content, identify the exact sequence of base column headers that correspond to data columns.
   - Ignore any spanning/grouping headers (e.g., "ρ (g·cm⁻³)" that spans sub-columns).
   - Only consider the **leaf-level header cells** that align with actual data columns in the body.
   - Extract their cleaned text as they appear left-to-right (normalize whitespace only). This gives you the true HTML column order.

2. Classify each column in parsed columns:
   - It is a "real" column if its "name" matches (exactly, after whitespace normalization) one of the leaf header texts from step 1.
   - Otherwise, it is an "inferred" column (e.g., "system", "T") — these do not appear in the HTML header.

3. Reorder the columns:
   - First, output all inferred columns, in the same relative order as they appear in $parsed_columns.
   - Then, output all real columns, in the exact left-to-right order they appear in the HTML table header (from step 1).

4. Rules:
   - DO NOT alter any field inside any column object.
   - DO NOT add, remove, or duplicate columns.
   - Every column in $parsed_columns must appear exactly once.
   - Matching between "name" and HTML header text is exact string match (after minimal whitespace normalization).

Output: a JSON array of the reordered column objects. No other text, explanations, or formatting.
''')


# ============== Prompt Templates (Old, for reference) ==============

# system_prompt_for_html_comparison = '''
# You are an expert data analyst specializing in scientific tables.
# '''

# user_prompt_for_html_comparison = Template('''
# You are given two imperfect extractions (A and B) of the same HTML table.

# Your task: fuse both to reconstruct a robust, flat schema with exactly the following fields per column:

# - "name": the cleaned base name of the column, derived directly from the original header text:
#     → For physical quantity columns: remove scale indicators (e.g., ×10⁶), units, and source/method tags, but keep the core symbol (e.g., "ρ", "u", "α").
#     → For contextual columns (e.g., those containing chemical names): use the exact header text with only minimal cleaning (e.g., "Pure liquid"), NOT generalized terms like "system" or "compound" unless the original header says so.
#     → UNDER NO CIRCUMSTANCES append suffixes like "_expt", "_lit", "_calc", etc. to the name.
# - "unit": the physical unit, usually in parentheses (e.g., "g·cm⁻³"). Use null if absent.
# - "scale": the scaling factor needed to recover SI or standard values.
#   → MUST be in scientific notation: e.g., 1e-3, 1e6, 5e-4. NEVER use "10⁻³", "×10^6", etc.
#   → If no scale, use null.
# - "source": inferred data origin for this entire column:
#     - Set to "lit" ONLY if the header or sample data contains clear literature indicators (e.g., "[24]", "(Lit)", citation in data).
#     - Otherwise, default to "expt".
#     → Choose exactly one: "lit" or "expt".
# - "method": the method or reference tag extracted ONLY from the column header (not from data).
#   → Examples: "FLT", "Ref[24]". Keep original form; do not add or remove brackets unless they are purely decorative.
#   → If none, use null.
# - "description": a short English explanation of the physical quantity or contextual meaning.

# Additionally:
# - If the table contains full-width rows (e.g., "1,2-Dichloroethane + Hexan-1-ol (298.15 K)"), extract structured context as separate columns:
#   - For chemical system → name: "system", unit: null, scale: null, source: null, method: null
#   - For temperature → name: "T", unit: "K", scale: null, source: null, method: null
#   - Include only if strongly supported by caption or table content.

# - Output every column that has actual data entries in the table body, including:
#     (a) Numerical/measurable columns (e.g., density, speed of sound),
#     (b) Categorical/contextual columns that identify the sample or substance (e.g., "Pure liquid"), which contain values like "Hexan-1-ol".
#   → These must be retained even if non-numeric.
# - DO NOT output merged/header-only cells that span multiple columns but have no data of their own (e.g., "ρ(g·cm⁻³)" when it only groups sub-columns).

# - **Critical retention rule**: Any column that contains at least one real data value in the table body (i.e., not just a header or empty cell) MUST be included in the output schema, even if its semantic meaning is unclear, its header is minimal (e.g., "x1", "ID"), or it lacks units, scale, or method information. Never omit a column solely due to ambiguous interpretation.

# Inputs:
# - Table caption: $table_caption
# - First ～ rows of Extraction A:
# $sample_a
# - First ～ rows of Extraction B:
# $sample_b

# Output format: a JSON array of objects with keys: "name", "unit", "scale", "source", "method", "description".
# Do not add any other fields or explanations.
# ''')

# postprocess_prompt = Template('''
# You are given:
# - Table caption: "$table_caption"
# - Parsed column metadata (JSON array): $parsed_columns
# - Raw extracted HTML table content (first few rows, including header):
# $raw_html_table

# Your task is to reorder the parsed columns as follows:

# 1. From the raw HTML table content, identify the exact sequence of base column headers that correspond to data columns.
#    - Ignore any spanning/grouping headers (e.g., "ρ (g·cm⁻³)" that spans sub-columns).
#    - Only consider the **leaf-level header cells** that align with actual data columns in the body.
#    - Extract their cleaned text as they appear left-to-right. This gives you the true HTML column order.

# 2. Classify each column in parsed columns:
#    - It is a "real" column if its "name" matches (exactly) one of the leaf header texts from step 1.
#    - Otherwise, it is an "inferred" column (e.g., "system", "T") — these do not appear in the HTML header.

# 3. Reorder the columns:
#    - First, output all inferred columns, in the same relative order as they appear in parsed columns.
#    - Then, output all real columns, in the exact left-to-right order they appear in the HTML table header (from step 1).

# 4. Rules:
#    - DO NOT alter any field inside any column object.
#    - DO NOT add, remove, or duplicate columns.
#    - Every column in parsed columns must appear exactly once.
#    - Matching between "name" and HTML header text is exact string match (after minimal whitespace normalization).

# Output: a JSON array of the reordered column objects. No other text.
# ''')
