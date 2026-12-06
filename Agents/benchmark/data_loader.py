# ====================================================================================
# Stage 2A data loader
# Loads optometry inputs, OT reference summaries and prompts from Agents/.
# Usage:
#    - list_case_ids() -> List[str]
#    - load_case(case_id: str) -> Dict[str, str]
#    - load_prompt(version: str) -> str
#    - load_text(path: str) -> str
# ====================================================================================

import os, sys

sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import re
from typing import Dict, List

AGENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# All 100 cases, files are named e.g. 032_Optom_Report_ref.txt / 001_OT_Summary_for_Review_v0.3_SI.txt
INPUT_DIR = os.path.join(AGENTS_DIR, "data", "90_Optometry_Inputs_txt")
REFERENCE_DIR = os.path.join(AGENTS_DIR, "data", "90_OT_Reference_Summaries_txt")
PROMPT_DIR = os.path.join(AGENTS_DIR, "prompts")


def load_text(path: str) -> str:
    """
    Read a text file, dropping the BOM left by the docx conversion.
    """
    with open(path, "r", encoding="utf-8-sig") as file:
        return file.read().strip()


def list_case_ids() -> List[str]:
    """
    Case ids (e.g. "032") that have both an optometry input and an OT reference summary.
    """
    input_ids = {re.match(r"(\d+)_", f).group(1) for f in os.listdir(INPUT_DIR)}
    reference_ids = {re.match(r"(\d+)_", f).group(1) for f in os.listdir(REFERENCE_DIR)}
    return sorted(input_ids & reference_ids)


def load_case(case_id: str) -> Dict[str, str]:
    """
    Load one case as {"case_id", "input", "reference"}.
    """
    return {
        "case_id": case_id,
        "input": load_text(_one_file(INPUT_DIR, case_id)),
        "reference": load_text(_one_file(REFERENCE_DIR, case_id)),
    }


def _one_file(folder: str, case_id: str) -> str:
    """
    The single file in folder whose name starts with "<case_id>_", raises if not exactly one.
    """
    matches = [f for f in os.listdir(folder) if f.startswith(f"{case_id}_")]
    if len(matches) != 1:
        raise FileNotFoundError(f"Case {case_id}: expected 1 file in {folder}, found {matches}")
    return os.path.join(folder, matches[0])


def load_prompt(version: str) -> str:
    """
    Load a prompt by version, e.g. "0_4" -> prompts/prompt_0_4.txt, "judge_0_1" -> prompts/judge_0_1.txt.
    """
    file_name = f"{version}.txt" if version.startswith("judge") else f"prompt_{version}.txt"
    return load_text(os.path.join(PROMPT_DIR, file_name))
