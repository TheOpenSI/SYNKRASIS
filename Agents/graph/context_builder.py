# ====================================================================================
# Deterministic graph search: new case -> development cases with the same phenotype
# (their primary or secondary phenotype = new case's primary) -> top-k of those by number
# of shared attributes -> their OT nodes as text.
# The case itself is always excluded (leave-one-out for development evaluation).
# Usage:
#    - build_context(case_id, graph, metadata, top_k=3) -> str
# ====================================================================================

from collections import defaultdict
from typing import Dict

from Agents.graph.graph_builder import case_attributes
from Agents.graph.ot_extractor import DOMAINS


def build_context(case_id: str, graph: Dict, metadata: Dict, top_k: int = 3) -> str:
    nodes = graph["nodes"]
    case_links = defaultdict(list)
    for case, node_id in graph["edges"]:
        case_links[case].append(node_id)

    target = case_attributes(metadata[case_id])
    phenotype = metadata[case_id]["primary_phenotype"]
    same_phenotype = {f"primary_phenotype={phenotype}", f"secondary_phenotype={phenotype}"}
    others = [c for c in case_links if c != case_id and same_phenotype & set(case_links[c])]
    if not others:
        raise ValueError(f"{case_id}: no development case with phenotype '{phenotype}'")
    shared = {c: [a for a in target if a in case_links[c]] for c in others}
    ranked = sorted(others, key=lambda c: (-len(shared[c]), c))[:top_k]

    unseen = [a for a in target if not any(a in case_links[c] for c in others)]
    lines = [
        "REFERENCE KNOWLEDGE FROM SIMILAR EXPERT-REVIEWED CASES",
        f"New case attributes: {'; '.join(target)}",
        f"Attributes not seen in any same-phenotype reference case: {'; '.join(unseen) or 'none'}",
    ]

    for rank, case in enumerate(ranked, 1):
        missed = [a for a in target if a not in shared[case]]
        lines += [
            "",
            f"Reference case {rank} ({case}): matches {len(shared[case])} of {len(target)} attributes",
            f"  Matched: {'; '.join(shared[case])}",
            f"  Not matched: {'; '.join(missed) or 'none'}",
            "  OT content from the expert reference summary:",
        ]
        ot = [nodes[n] for n in case_links[case] if nodes[n]["type"] == "ot"]
        for domain in DOMAINS:
            phrases = [n["text"] for n in ot if n["domain"] == domain]
            if phrases:
                lines.append(f"  - {domain.replace('_', ' ')}: {'; '.join(phrases)}")

    return "\n".join(lines)
