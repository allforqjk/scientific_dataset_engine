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
            raw_html_table=formatted_preview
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
    → For physical quantity columns: remove scale indicators (e.g., ×10⁶), units, and source/method tags, but keep the core symbol (e.g., "ρ", "u", "α").
    → For contextual columns (e.g., chemical identifiers): use the exact header text with only minimal cleaning (e.g., "Pure liquid"), NOT generalized terms like "system" or "compound" unless the original header says so.
    → UNDER NO CIRCUMSTANCES append suffixes like "_expt", "_lit", "_calc", etc. to the name.
- "unit": the physical unit, usually in parentheses (e.g., "g·cm⁻³"). Use null if absent.
- "scale": the scaling factor needed to recover SI or standard values.
  → MUST be in scientific notation: e.g., 1e-3, 1e6, 5e-4. NEVER use "10⁻³", "×10^6", etc.
  → If no scale, use null.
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
- If the table contains full-width or partial-span rows that define experimental conditions (e.g., <td colspan="4">Nominal temperature 300 K</td>), extract those conditions as separate contextual columns:
  - For temperature → name: "T", unit: "K", scale: null, source: null, method: null
  - For composition from caption (e.g., "x_{\\mathrm{CH_4}} = 0.2493") → name: "x_CH4", unit: null, scale: null, source: "expt", method: null
- Output every distinct physical or contextual variable only once, even if it appears in multiple column groups.

- Special handling for side-by-side condition blocks:
    → If the table presents identical measurement columns (e.g., p, ρ, λ, U) in adjacent groups, each labeled by a distinct experimental condition (e.g., via <td colspan> headers like "Nominal temperature 300 K" and "325 K"),
    → THEN: DO NOT duplicate the measurement columns.
    → INSTEAD: extract the varying condition (e.g., temperature) as a new contextual column named "T" (unit: "K"), and output each physical quantity only once.
    → The resulting schema must be flat, minimal, and suitable for long-format data representation (one row per observation).

- Output every column that corresponds to a measurable or identifying variable present in the data, including:
    (a) Numerical/measurable columns (e.g., density, thermal conductivity),
    (b) Contextual columns that identify composition, temperature, or system.
  → These must be retained even if non-numeric.
- DO NOT output merged/grouping headers that span sub-columns but contain no data themselves (e.g., a super-header "Thermal properties").

- **Critical retention rule**: Any variable that appears in the table body—even with minimal headers like "x1"—must be included if it carries data. However, when the same variable appears under different conditions, represent it once and promote the condition to a separate column.

Inputs:
- Table caption: $table_caption
- First few rows of the HTML table extraction (including header and some data rows):
$table_sample

Output format: a JSON array of objects with keys: "name", "unit", "scale", "source", "method", "description".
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

Your task is to reorder the parsed columns as follows:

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




















system_prompt_for_html_comparison = '''
You are an expert data analyst specializing in scientific tables.  
'''

user_prompt_for_html_comparison = Template('''
You are given two imperfect extractions (A and B) of the same HTML table.

Your task: fuse both to reconstruct a robust, flat schema with exactly the following fields per column:

- "name": the cleaned base name of the column, derived directly from the original header text:
    → For physical quantity columns: remove scale indicators (e.g., ×10⁶), units, and source/method tags, but keep the core symbol (e.g., "ρ", "u", "α").
    → For contextual columns (e.g., those containing chemical names): use the exact header text with only minimal cleaning (e.g., "Pure liquid"), NOT generalized terms like "system" or "compound" unless the original header says so.
    → UNDER NO CIRCUMSTANCES append suffixes like "_expt", "_lit", "_calc", etc. to the name.
- "unit": the physical unit, usually in parentheses (e.g., "g·cm⁻³"). Use null if absent.
- "scale": the scaling factor needed to recover SI or standard values.
  → MUST be in scientific notation: e.g., 1e-3, 1e6, 5e-4. NEVER use "10⁻³", "×10^6", etc.
  → If no scale, use null.
- "source": inferred data origin for this entire column:
    - Set to "lit" ONLY if the header or sample data contains clear literature indicators (e.g., "[24]", "(Lit)", citation in data).
    - Otherwise, default to "expt".
    → Choose exactly one: "lit" or "expt".
- "method": the method or reference tag extracted ONLY from the column header (not from data).
  → Examples: "FLT", "Ref[24]". Keep original form; do not add or remove brackets unless they are purely decorative.
  → If none, use null.
- "description": a short English explanation of the physical quantity or contextual meaning.

Additionally:
- If the table contains full-width rows (e.g., "1,2-Dichloroethane + Hexan-1-ol (298.15 K)"), extract structured context as separate columns:
  - For chemical system → name: "system", unit: null, scale: null, source: null, method: null
  - For temperature → name: "T", unit: "K", scale: null, source: null, method: null
  - Include only if strongly supported by caption or table content.

- Output every column that has actual data entries in the table body, including:
    (a) Numerical/measurable columns (e.g., density, speed of sound),
    (b) Categorical/contextual columns that identify the sample or substance (e.g., "Pure liquid"), which contain values like "Hexan-1-ol".
  → These must be retained even if non-numeric.
- DO NOT output merged/header-only cells that span multiple columns but have no data of their own (e.g., "ρ(g·cm⁻³)" when it only groups sub-columns).

- **Critical retention rule**: Any column that contains at least one real data value in the table body (i.e., not just a header or empty cell) MUST be included in the output schema, even if its semantic meaning is unclear, its header is minimal (e.g., "x1", "ID"), or it lacks units, scale, or method information. Never omit a column solely due to ambiguous interpretation.

Inputs:
- Table caption: $table_caption
- First ～ rows of Extraction A:
$sample_a
- First ～ rows of Extraction B:
$sample_b

Output format: a JSON array of objects with keys: "name", "unit", "scale", "source", "method", "description".
Do not add any other fields or explanations.
''')

postprocess_prompt = Template('''
You are given:
- Table caption: "$table_caption"
- Parsed column metadata (JSON array): $parsed_columns
- Raw extracted HTML table content (first few rows, including header): 
$raw_html_table

Your task is to reorder the parsed columns as follows:

1. From the raw HTML table content, identify the exact sequence of base column headers that correspond to data columns.
   - Ignore any spanning/grouping headers (e.g., "ρ (g·cm⁻³)" that spans sub-columns).
   - Only consider the **leaf-level header cells** that align with actual data columns in the body.
   - Extract their cleaned text as they appear left-to-right. This gives you the true HTML column order.

2. Classify each column in parsed columns:
   - It is a "real" column if its "name" matches (exactly) one of the leaf header texts from step 1.
   - Otherwise, it is an "inferred" column (e.g., "system", "T") — these do not appear in the HTML header.

3. Reorder the columns:
   - First, output all inferred columns, in the same relative order as they appear in parsed columns.
   - Then, output all real columns, in the exact left-to-right order they appear in the HTML table header (from step 1).

4. Rules:
   - DO NOT alter any field inside any column object.
   - DO NOT add, remove, or duplicate columns.
   - Every column in parsed columns must appear exactly once.
   - Matching between "name" and HTML header text is exact string match (after minimal whitespace normalization).

Output: a JSON array of the reordered column objects. No other text.
''')
