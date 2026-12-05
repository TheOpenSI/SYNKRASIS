# ====================================================================================
# Build the knowledge graph end to end and print example contexts.
#   1. LLM extracts OT nodes from each development case's OT reference summary
#   2. Parse + validate responses
#   3. Build graph from metadata + OT nodes, save graph.json
#   4. Print the context for one development case (leave-one-out) and one test case
# Run from the repo root: python Agents/graph/run_graph.py
# ====================================================================================

import os, sys

sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import json
from pathlib import Path
from dotenv import load_dotenv

from services.LLM.Ollama.OllamaClient import OllamaClient
from Agents.graph import ot_extractor
from Agents.graph.graph_builder import METADATA_PATH, build_graph, development_ids
from Agents.graph.context_builder import build_context

# All 70 development cases from train_test_split.csv, held-out cases never enter the graph
CASE_IDS = sorted(development_ids())
load_dotenv(f"{os.path.dirname(os.path.abspath(__file__))}/../../.env")
MODEL = os.environ["GRAPH_OT_MODEL"]  # Ollama tag, e.g. phi4-mini, qwen2.5:72b
HOST = "localhost"
OUT_DIR = Path("Agents/data/graph")


if __name__ == "__main__":
    responses_dir = OUT_DIR / "ot_responses" / MODEL
    llm = OllamaClient(model_name=MODEL, container_name=HOST,
                       options={"temperature": 0, "seed": 42, "num_ctx": 8192})
    ot_extractor.run(CASE_IDS, llm, responses_dir)

    ot_nodes = {case_id: ot_extractor.parse(case_id, responses_dir) for case_id in CASE_IDS}
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    graph = build_graph(CASE_IDS, metadata, ot_nodes)
    (OUT_DIR / f"graph_{MODEL.replace(':', '_')}.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")

    types = [n["type"] for n in graph["nodes"].values()]
    print({t: types.count(t) for t in set(types)}, "edges:", len(graph["edges"]))

    print("\n===== Development case (leave-one-out): Case_033 =====")
    print(build_context("Case_033", graph, metadata))
    print("\n===== Held-out case: Case_015 =====")
    print(build_context("Case_015", graph, metadata))
