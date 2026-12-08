import os
import sys
import csv

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from Agents.benchmark.BenchmarkRunner import BenchmarkRunner
from utils.ascii.synkrasis import print_synkrasis_logo
from utils.output_message_format.output_colour import Colour

# Candidate models as "backend:model", backend is openai or ollama, e.g. "ollama:llama3.1:8b"
MODELS = [
    "ollama:gpt-oss:20b", 
    "ollama:qwen3:32b", 
    "ollama:qwen2.5:32b",
    "ollama:phi4:14b", 
    "ollama:medgemma:27b"
]

JUDGES = ["ollama:qwen2.5:72b", "ollama:llama3.3:70b", "ollama:mixtral:8x22b"]

# Generation prompt, results go to Agents/results/prompt03 for "0_3"
PROMPT_VERSION = "0_3_graph"

# Knowledge graph built from the 70 development cases (Agents/graph/run_graph.py), None = no context
# GRAPH_PATH = "Agents/data/graph/graph_qwen2.5_72b.json"
GRAPH_PATH = None
RUN_NAME = "heldout_prompt03"


def held_out_ids():
    """
    The 30 held-out case ids from the split, e.g. "015"
    """
    with open("Agents/data/metadata/train_test_split.csv") as file:
        return [row["case_id"].split("_")[1] for row in csv.DictReader(file) if row["split"] == "test"]


def main():
    print_synkrasis_logo()
    runner = BenchmarkRunner(models=MODELS,
                             judges=JUDGES,
                             prompt_version=PROMPT_VERSION,
                             case_ids=held_out_ids(),
                             run_name=RUN_NAME,
                             graph_path=GRAPH_PATH)
    summary = runner.run()
    print(summary.to_string(index=False))


if __name__ == '__main__':
    main()
