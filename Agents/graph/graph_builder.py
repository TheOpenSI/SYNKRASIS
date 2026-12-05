# ====================================================================================
# Builds the knowledge graph from development cases only.
#   case node      -- one per development case
#   attribute node -- optometry metadata value, e.g. "va_band=moderate", shared across cases
#   ot node        -- one extracted OT phrase from that case's reference summary
# Edges: case -> attribute, case -> ot
# Usage:
#    - case_attributes(meta) -> List[str]
#    - build_graph(case_ids, metadata, ot_nodes) -> Dict
# ====================================================================================

import csv
from pathlib import Path
from typing import Dict, List

SPLIT_PATH = Path("Agents/data/metadata/train_test_split.csv")
METADATA_PATH = Path("Agents/data/metadata/full_consolidated_metadata.json")

# Optometry-side fields only. falls_risk_level and has_clinical_followup_section come from
# the OT reference summary, so a new case would not have them. complexity is left out:
# 76 of 100 cases are "complex", so a match says almost nothing.
SINGLE_FIELDS = ["primary_phenotype", "secondary_phenotype", "primary_diagnosis",
                 "va_band", "contrast_band", "stereo_testable"]


def case_attributes(meta: Dict) -> List[str]:
    """
    Attribute node ids for one case, e.g. ["primary_phenotype=Central vision loss phenotype", ...]
    Missing (null) values are not nodes.
    """
    attributes = [f"{field}={meta[field]}" for field in SINGLE_FIELDS if meta[field] is not None]
    attributes += [f"modifier={modifier}" for modifier in meta["modifiers"]]
    return attributes


def development_ids() -> set:
    with open(SPLIT_PATH) as file:
        return {row["case_id"] for row in csv.DictReader(file) if row["split"] == "development"}


def build_graph(case_ids: List[str], metadata: Dict, ot_nodes: Dict[str, Dict[str, List[str]]]) -> Dict:
    """
    Args:
        case_ids: development cases to include
        metadata: full_consolidated_metadata.json content
        ot_nodes: {case_id: {domain: [phrases]}} from ot_extractor.parse

    Returns:
        {"nodes": {id: {...}}, "edges": [[case_id, node_id], ...]}
    """
    not_development = set(case_ids) - development_ids()
    if not_development:
        raise ValueError(f"Held-out cases must not enter the graph: {sorted(not_development)}")

    nodes, edges = {}, []
    for case_id in case_ids:
        nodes[case_id] = {"type": "case"}

        for attribute in case_attributes(metadata[case_id]):
            field, value = attribute.split("=", 1)
            nodes[attribute] = {"type": "attribute", "field": field, "value": value}
            edges.append([case_id, attribute])

        for domain, phrases in ot_nodes[case_id].items():
            for i, phrase in enumerate(phrases):
                node_id = f"{case_id}/{domain}/{i}"
                nodes[node_id] = {"type": "ot", "domain": domain, "text": phrase}
                edges.append([case_id, node_id])

    return {"nodes": nodes, "edges": edges}
