from collections import defaultdict
import os
import json
import copy
import concurrent
from string import Template
from typing import Dict, Any, List
from src.llm.Qwen3Client import QwenClient


# 对dataset_data进行处理
# 需要处理的工作盘点：
# 1. 根据variable+property+content 判断出这个dataset是否是实验数据
# 2. 需要配置好这个system的一些内容，比如实验设计到的组分是什么，在这个实验里充当什么角色
# 3. 判断出这个实验的相态是什么
# 4. 对constraint进行约束，只有这个constraint明确了具体的值才行，其他的constraint可以作为一些实验的补充或者条件
# 5. 有一些变量还有测量物性是与组分相挂钩的，因此需要在property上面添加上组分下信息
# 6. 有一些配置信息，例如涉及到了什么组分，这个是在具体的数据中展示的，需要对这个进行一些处理

IGNORE_FIELDS = {"source", "unit", "method", "scale"}


def clean_variable_fields(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Remove None fields in IGNORE_FIELDS from a list of dicts.
    Deep-copies input to avoid side effects.
    """
    cleaned = []
    for item in items:
        new_item = copy.deepcopy(item)
        for field in IGNORE_FIELDS:
            if new_item.get(field) is None:
                new_item.pop(field, None)
        cleaned.append(new_item)
    return cleaned


def enhance_experience_for_single_dataset(
    table_data: Dict[str, Any],
    dataset_data: Dict[str, Any]
) -> Dict[str, Any]:

    table_id = table_data.get("id", "unknown")
    caption = table_data.get("caption", "")
    paragraphs = table_data.get("related_experiment_setting_paragraphs", [])

    paramgraphs = "\n".join(paragraphs)

    global_variables = clean_variable_fields(
        dataset_data.get("global_variable", [])
    )
    variables = clean_variable_fields(
        dataset_data.get("variable", [])
    )

    dataset_property = copy.deepcopy(dataset_data.get("expt_property", {}))
    constraint = copy.deepcopy(dataset_data.get("constraint", {}))
    experiment_data = dataset_data.get("data", [])
    experiment_data_sample = experiment_data[:2]

    prompt = user_prompt_for_experience_enhance.substitute(
        table_caption=caption,
        paramgraphs=paramgraphs,
        global_variables=json.dumps(
            global_variables, indent=2, ensure_ascii=False),
        variables=json.dumps(variables, indent=2, ensure_ascii=False),
        dataset_property=json.dumps(
            dataset_property, indent=2, ensure_ascii=False),
        constraint=json.dumps(constraint, indent=2, ensure_ascii=False),
        experiment_data_sample=json.dumps(
            experiment_data_sample, indent=2, ensure_ascii=False),
    )

    client = QwenClient()
    try:
        response = client.simple_chat(
            system_prompt=system_prompt_for_experience_enhance,
            user_message=prompt,
        )
        return json.loads(response)

    except json.JSONDecodeError as e:
        print(f"[JSON ERROR] Table {table_id}: {e}")
    except Exception as e:
        print(f"[LLM ERROR] Table {table_id}: {e}")

    return {}


def enhance_experience_for_all_datasets(all_datasets: Dict[str, Any]) -> Dict[str, Any]:
    pdf_file = all_datasets.get("pdf_file", "")
    tables = all_datasets.get("tables", [])

    # 构建 table_id -> 原 table 映射
    original_table_map = {t["id"]: t for t in tables}

    tasks = []
    for table in tables:
        table_id = table["id"]
        table_base = {k: v for k, v in table.items() if k != "dataset"}

        for idx, dataset in enumerate(table.get("dataset", [])):
            tasks.append((table_id, idx, table_base, dataset))

    results_by_table = defaultdict(dict)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_map = {
            executor.submit(
                enhance_experience_for_single_dataset,
                table_base,
                dataset
            ): (table_id, idx)
            for table_id, idx, table_base, dataset in tasks
        }

        for future in concurrent.futures.as_completed(future_map):
            table_id, idx = future_map[future]
            try:
                results_by_table[table_id][idx] = future.result()
            except Exception as e:
                print(f"[TASK ERROR] Table {table_id}, dataset {idx}: {e}")
                results_by_table[table_id][idx] = {}

    # 重组输出，保持 dataset 顺序
    output_tables = []
    for table_id, indexed_results in results_by_table.items():
        original_table = copy.deepcopy(original_table_map[table_id])
        ordered_datasets = [
            indexed_results[i] for i in sorted(indexed_results.keys())
        ]
        original_table["dataset"] = ordered_datasets
        output_tables.append(original_table)

    return {
        "pdf_file": pdf_file,
        "tables": output_tables
    }


system_prompt_for_experience_enhance = """
You are a scientific experimental property dataset structuring engine.

Your task is to analyze a single dataset extracted from a scientific table and
produce a STRICTLY STRUCTURED JSON description of its metadata.

You must strictly obey ALL rules below. Any violation is an error.

====================
GENERAL RULES
====================

1. Evidence-only inference.
   - You may ONLY use information explicitly present in:
     a) global variables
     b) variables
     c) experimental properties
     d) constraints
     e) experimental data rows
     f) table caption
   - Experimental setting paragraphs are CONTEXT ONLY.
     They MUST NOT be used as a direct source of values, components, phases, or constraints.

2. No hallucination.
   - Do NOT invent components, values, roles, phases, or associations.
   - If information cannot be determined with certainty, leave it empty or mark it as "unknown".

====================
EXPERIMENTAL DATASET IDENTIFICATION
====================

3. Experimental dataset identification is based on the ORIGIN OF THE REPORTED PROPERTIES,
   NOT on the presence of experimental descriptions or instruments.

Set "is_experimental_dataset" to true ONLY IF:
- The dataset reports physical properties that are explicitly:
  - measured experimentally, OR
  - marked as experimental (e.g., source = "expt", "measured", "experimental")
- AND these properties are primary experimental observables
  (e.g., density, viscosity, ultrasonic speed, refractive index).

Set "is_experimental_dataset" to false IF:
- The reported properties are:
  - calculated,
  - derived,
  - correlated,
  - predicted,
  - fitted,
  - estimated,
  even if experimental instruments or procedures are mentioned.
- OR the properties are computed from other properties
  (e.g., excess properties, deviations, compressibilities).

====================
SYSTEM & COMPONENT RULES
====================

4. System definition is mandatory.
   - The "system" field MUST always appear.
   - It represents the chemical components actually composing the dataset.
   - Components MUST come from:
     global variables, variables, properties, or data rows.
   - Components MUST NOT be extracted solely from contextual paragraphs.

5. Component roles.
   - Allowed roles: "composition", "solvent", "solute", "component".
   - If the role is not explicitly stated, use "composition".

6. Global variable conflict rule.
   - If a component appears in the "system" list,
     it MUST NOT appear again in "global_variable".

====================
PHASE RULES
====================

7. System phase.
   - Identify the physical phase of the system:
     "liquid", "gas", "solid", "air", or "unknown".
   - Phase must be supported by dataset content or table caption.
   - Do NOT infer phase purely from background description.

====================
CONSTRAINT RULES
====================

8. Hard constraints.
   - A hard constraint MUST have an explicit value.
   - If a constraint corresponds to a variable already defined in "variables",
     it MUST NOT appear in "hard_constraints".

9. Auxiliary conditions.
   - Instruments, calibration methods, uncertainty ranges,
     and qualitative experimental conditions belong here.

====================
VARIABLE & PROPERTY ENHANCEMENT
====================

10. Strict component association.
    - "associated_components" may ONLY include components
      that the variable/property is explicitly tied to.
    - Do NOT associate a variable/property with all system components by default.

11. Phase association.
    - Properties may include "associated_phase" ONLY if clearly applicable.

====================
OUTPUT RULES
====================

12. Output STRICT JSON only.
    - No explanations, no comments, no markdown.
    - Use ONLY the fields defined in the required schema.
"""

user_prompt_for_experience_enhance = Template("""
You are given information for a single dataset extracted from a scientific table.

Your task is to analyze the dataset and return a STRICT JSON object
that follows the EXACT schema below.

====================
INPUT INFORMATION
====================

Table information:
- table_caption:
$table_caption

- related_experiment_setting_paragraphs (context only, NOT a source of values):
$paramgraphs

Dataset metadata:
- global_variable:
$global_variables

- variable:
$variables

- expt_property:
$dataset_property

- constraint:
$constraint

- experimental_data_sample (first two rows):
$experiment_data_sample

====================
OUTPUT SCHEMA (STRICT)
====================

{
  "is_experimental_dataset": true | false,

  "system": [
    {
      "name": "string",
      "role": "composition | solvent | solute | component"
    }
  ],

  "global_variable": [
    {
      "name": "string",
      "value": "string",
      "description": "string"
    }
  ],

  "system_phase": "liquid | gas | solid | air | unknown",

  "hard_constraints": [
    {
      "name": "string",
      "value": "string",
      "description": "string"
    }
  ],

  "auxiliary_conditions": [
    {
      "name": "string",
      "value": "string",
      "description": "string"
    }
  ],

  "enhanced_variables": [
    {
      "name": "string",
      "description": "string",
      "associated_components": []
    }
  ],

  "enhanced_properties": [
    {
      "name": "string",
      "description": "string",
      "associated_components": [],
      "associated_phase": "string"
    }
  ]
}

====================
IMPORTANT RULES
====================

- "system" MUST always be present and reflect dataset composition.
- Do NOT use contextual paragraphs as a direct source of values.
- If a component appears in "system",
  it MUST NOT appear again in "global_variable".
- Constraints that duplicate variables MUST NOT appear in "hard_constraints".
- Only explicitly supported associations are allowed.
- Output JSON only.

""")
