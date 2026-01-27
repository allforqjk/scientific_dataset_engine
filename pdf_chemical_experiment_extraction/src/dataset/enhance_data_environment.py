import os
import json

from string import Template
from src.llm.ParateraQwenClient import ParateraQwenClient
from src.utils.previewUtils import get_first_n_json_records
from src.utils.formatUtils import safe_json_loads


def enhance_data_environment(merged_tables_data):
    llm_client = ParateraQwenClient()
    for table_data in merged_tables_data:
        analysis_table_type = table_data.get("analysis_table_type", "")
        if analysis_table_type not in ["experience", "experience and literature"]:
            continue
        table_caption = table_data.get("table_caption", "")
        table_related_segments = table_data.get(
            "related_experiment_setting_segments", [])
        related_text = ",".join(
            [seg.get("content", "") for seg in table_related_segments]
        )
        table_header = table_data.get("analysis_table_format_final", [])
        table_data_rows = table_data.get("table_data_rows", [])
        preview_data_rows = get_first_n_json_records(table_data_rows, 3)
        # Step 1: Enhance table headers and get compounds information
        prompt_1 = user_prompt_for_table_headers_and_compounds.substitute(
            caption=table_caption,
            related_text=related_text,
            table_headers=json.dumps(table_header, ensure_ascii=False),
        )
        response_1 = llm_client.simple_chat(
            user_message=prompt_1,
        )
        enhanced_result_1 = safe_json_loads(response_1)
        table_data["enhanced_table_headers"] = enhanced_result_1.get(
            "enhanced_table_headers", [])
        table_data["compounds_information"] = enhanced_result_1.get(
            "compounds_information", {})
        # Step 2: Extract quantitative experimental configurations
        prompt = user_prompt_for_quantitative_experimental_configurations.substitute(
            caption=table_caption,
            related_text=related_text,
            table_headers=json.dumps(table_header, ensure_ascii=False),
        )
        response = llm_client.simple_chat(
            user_message=prompt,
        )
        extracted_configurations = safe_json_loads(response)
        table_data["quantitative_experimental_configurations"] = (
            extracted_configurations
        )
    return merged_tables_data


from string import Template

user_prompt_for_quantitative_experimental_configurations = Template("""
You are an expert in scientific table analysis.

Your task is to extract quantitative experimental configurations
that DEFINE THE PHYSICAL OR CHEMICAL STATE of the system represented
by EACH DATA ROW in THIS table.

============================================================
INPUT
============================================================

Table caption:
$caption

Related text:
$related_text

Table headers (JSON array):
$table_headers

============================================================
CRITICAL DEFINITION (READ CAREFULLY)
============================================================

A quantitative experimental configuration is NOT:
- any number mentioned in the paper
- any summary, range, minimum, or maximum of table variables
- any measurement protocol, instrument setting, or validation detail
- any paper-level statistic

A quantitative experimental configuration IS:
- a FIXED condition that applies to ALL rows in the table
- a condition that DEFINES the thermodynamic or chemical STATE
  of the system whose property is reported
- a condition that is NOT already represented by a table header

If a value does NOT change the physical meaning of the reported property,
it MUST NOT be extracted.

============================================================
MANDATORY ACCEPTANCE CRITERIA (ALL MUST HOLD)
============================================================

You may extract a configuration ONLY IF ALL conditions below are satisfied:

A. State-defining
   - The configuration defines the thermodynamic or chemical state
     of the system (e.g., composition, background medium).
   - Example: fixed mixture composition ✔
   - Counterexample: number of measurements ✘

B. Header-exclusive
   - The configuration is NOT represented by any table header
     and is NOT a summary or range of a header variable.
   - Example: composition when no composition column exists ✔
   - Counterexample: temperature range when T(K) is a column ✘

C. Table-invariant
   - The configuration applies IDENTICALLY to all rows in the table.
   - Ranges describing data coverage do NOT qualify.

D. Programmatically usable
   - The configuration could be used as a condition for filtering,
     grouping, or interpreting the data.

============================================================
EXPLICITLY FORBIDDEN (MUST NEVER APPEAR)
============================================================

- number_of_measurements
- number_of_isotherms
- temperature ranges if temperature is a table column
- pressure ranges if pressure is a table column
- minimum / maximum / limit values of table variables
- heat production, temperature increase, power, time intervals
- uncertainty, confidence level, validation statements
- any methodological or procedural description

============================================================
OUTPUT FORMAT
============================================================

Return a JSON ARRAY.

Each item MUST have EXACTLY this structure:

{
  "name": "",
  "value": "",
  "unit": "",
  "description": ""
}

- value MUST be a single numeric value or fixed categorical value.
- Numeric ranges are NOT allowed unless the quantity is NOT a table variable
  and the range itself defines the state.
- If NO valid configuration exists, return an EMPTY array.

============================================================
FINAL INSTRUCTION
============================================================

If you are uncertain whether a value truly defines the physical or chemical
state of the system represented by each data row, DO NOT extract it.

Return JSON ONLY. No explanations.
""")



from string import Template

user_prompt_for_table_headers_and_compounds = Template("""
You are an expert in scientific table interpretation.

Your task is to:
1) Enhance table headers
2) Determine the experimental compounds represented by THIS table

============================================================
INPUT
============================================================

Table caption:
$caption

Related text:
$related_text

Table headers (JSON array):
$table_headers

============================================================
TASK 1: Enhance table headers
============================================================

For EACH table header, generate:

{
  "name": "",
  "unit": "",
  "scale": "",
  "brief_description": ""
}

RULES:
- Use raw_name as the ONLY source for unit and scale.
- Do NOT invent missing information.
- Headers ALWAYS represent variables (row-varying data).

------------------------------------------------------------
UNIT AND SCALE RULES
------------------------------------------------------------

- SI-prefixed units (mm, MPa, μm, etc.):
    unit = prefixed unit
    scale = "1e0"

- Explicit multipliers (e.g., 1000*m, 1e3 m):
    unit = base unit
    scale = scientific notation multiplier

- "%" → unit="%", scale="1e0"
- Dimensionless → unit="", scale="1e0"

============================================================
TASK 2: Experimental compounds (TABLE-SCOPED)
============================================================

Determine the chemical system represented by the DATA ROWS of THIS table.

DECISION RULES:

1. compounds_ref_header_name must ONLY reference a table header that explicitly distinguishes chemical identity between rows.
   Examples of valid headers: "compound", "species", "component", "fluid", "solute", "glycol".

2. DO NOT use headers representing physical or experimental variables as compounds_ref_header_name:
   - temperature
   - pressure
   - density
   - mole fraction
   - mass fraction
   - any experimental condition

3. If NO header explicitly indexes compounds, set:
   "compounds_ref_header_name": ""

4. Compounds list must include all chemical species in this table.
   - Do NOT embed composition values into compound names.
   - For mixtures, list each base component separately.

Correct example:
  ["carbon dioxide", "methane"]

Incorrect example:
  ["carbon dioxide-methane mixture (x_CH4 = 0.2493)"]

============================================================
FINAL OUTPUT FORMAT
============================================================

Return ONE JSON object:

{
  "enhanced_table_headers": [],
  "compounds_information": {
    "compounds_ref_header_name": "",
    "compounds": []
  }
}

Return JSON ONLY. No explanations.
""")
