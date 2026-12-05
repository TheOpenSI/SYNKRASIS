# ====================================================================================
# OT node extraction: OT reference summary -> {domain: [phrases]} using an LLM.
# Raw responses are saved, so parsing can be re-run without calling the LLM again.
# Usage:
#    - run(case_ids, llm, responses_dir, overwrite=False)
#    - parse(case_id, responses_dir) -> Dict[str, List[str]]
# ====================================================================================

import os, sys

sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import json
from pathlib import Path
from typing import Dict, List

from utils.output_message_format.output_colour import print_info

OT_DIR = Path("Agents/data/90_OT_Reference_Summaries_txt")
PROMPT_PATH = Path("Agents/prompts/ot_extract.txt")
DOMAINS = [
    "vision_issues", "mobility_falls", "adl_iadl", "participation", "environment",
    "driving_transport", "mobility_strategies", "environmental_modifications",
    "task_adaptations", "education_support", "referrals", "assessment_priorities",
]


def load_summary(case_id: str) -> str:
    """
    Read the OT reference summary for "Case_032" -> 032_OT_Summary*.txt
    """
    number = case_id.split("_")[1]
    paths = list(OT_DIR.glob(f"{number}_OT_Summary*.txt"))
    if len(paths) != 1:
        raise FileNotFoundError(f"{case_id}: expected 1 OT summary, found {paths}")
    return paths[0].read_text(encoding="utf-8-sig").strip()


def run(case_ids: List[str], llm, responses_dir: Path, overwrite: bool = False) -> None:
    """
    Call the LLM on each case's OT summary and save the raw response.
    """
    responses_dir.mkdir(parents=True, exist_ok=True)
    llm.set_system_prompt(PROMPT_PATH.read_text(encoding="utf-8"))
    for case_id in case_ids:
        target = responses_dir / f"{case_id}.txt"
        if target.exists() and not overwrite:
            continue
        response = llm.generate_response(load_summary(case_id))
        if not response:
            raise ValueError(f"{case_id}: empty response")
        target.write_text(response, encoding="utf-8")
    print_info(f"OT extraction: {len(case_ids)} cases in {responses_dir}")


def parse(case_id: str, responses_dir: Path) -> Dict[str, List[str]]:
    """
    Parse a saved response. Raises if the JSON or its keys are not exactly as expected.
    """
    text = (responses_dir / f"{case_id}.txt").read_text(encoding="utf-8").strip()
    if "```" in text:
        text = text.split("```json")[-1].split("```")[0].strip()
    nodes = json.loads(text)

    if set(nodes) != set(DOMAINS):
        raise ValueError(f"{case_id}: keys differ, missing {set(DOMAINS) - set(nodes)}, "
                         f"extra {set(nodes) - set(DOMAINS)}")
    for domain, phrases in nodes.items():
        if not isinstance(phrases, list) or not all(isinstance(p, str) for p in phrases):
            raise ValueError(f"{case_id}: '{domain}' is not a list of strings: {phrases!r}")
    return {domain: [p.strip() for p in nodes[domain] if p.strip()] for domain in DOMAINS}
