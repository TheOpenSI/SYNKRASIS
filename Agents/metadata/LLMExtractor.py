from __future__ import annotations

import sys, os
sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import json
import re
from pathlib import Path
from collections import Counter, defaultdict

from utils.output_message_format.output_colour import print_warning, print_info
from services.LLM.Ollama.OllamaClient import OllamaClient


class LLMExtractor:

    def __init__(
        self,
        reports_folder: str | Path,
        responses_folder: str | Path,
        prompt_path: str | Path,
    ) -> None:
        self.reports_folder = Path(reports_folder)
        self.responses_folder = Path(responses_folder)
        self.system_prompt = Path(prompt_path).read_text(encoding="utf-8")
        self.source = ""
        self.cases_with_warnings = set()
        self.filename_id = re.compile(r"^(?:Case_)?(\d+)_")
        self.text_id = re.compile(r"\A\s*Case\s+(\d+)\b")
        self.json_block = re.compile(r"```json\s*(.*?)```", re.DOTALL)



    def run(self, models: list[OllamaClient], overwrite: bool = False) -> None:
        """
        Run the models on the reports and save their responses.
        """
        reports = self._reports()
        for model in models:
            folder = self.responses_folder / model.model_name
            folder.mkdir(parents=True, exist_ok=True)
            model.set_system_prompt(self.system_prompt)
            
            for case_id, path in reports.items():
                target = folder / f"{case_id}.txt"
                if target.exists() and not overwrite:
                    continue
                self.source = f"{model.model_name} {case_id}"
                response = model.generate_response(self._read(path))
                if not response:
                    self._fail("empty response")
                    raise ValueError(f"{self.source}: empty response")
                target.write_text(response, encoding="utf-8")
            saved = len(list(folder.glob("*.txt")))
            print_info(f"{model.model_name}: {saved} of {len(reports)} responses saved")


    def analyse(self, output: str | Path) -> None:
        models = sorted(p.name for p in self.responses_folder.iterdir() if p.is_dir())
        if not models:
            raise ValueError(f"No model folders in {self.responses_folder}")
        
        llm_metadata = defaultdict(list)
        for model in models:
            llm_response_paths = list((self.responses_folder / model).glob("*.txt"))
            for path in llm_response_paths:
                case_id = path.stem
                answer = self._process_llm_response(model, case_id)
                complexity = answer["complexity"]
                llm_metadata[case_id].append(complexity)

        majority_analysis = self._majority(llm_metadata)

        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(majority_analysis, indent=2), encoding="utf-8")


    def _process_llm_response(self, model: str, case_id: str) -> dict[str, str]:
        """
        Retrieve the answers from a model's response for a specific case ID.
        Extracts the last JSON block from the response file and validates the answers.

        Args:
            model (str): The name of the model.
            case_id (str): The case ID.
        
        Returns:
            dict: {"complexity": "simple" | "moderate" | "complex"}
        """
        self.source = f"{model} {case_id}"
        path = self.responses_folder / model / f"{case_id}.txt"
        if not path.exists():
            self._fail("no saved response")
            raise FileNotFoundError(f"{self.source}: no saved response")
        blocks = self.json_block.findall(path.read_text(encoding="utf-8"))
        if not blocks:
            self._fail("no json block in response")
            raise ValueError(f"{self.source}: no json block in response")
        
        try:
            label = json.loads(blocks[-1])["complexity"]
        except (json.JSONDecodeError, KeyError) as error:
            self._fail(f"bad json: {error}")
            raise

        if label not in ("simple", "moderate", "complex"):
            self._fail(f"invalid label: {label!r}")
            raise ValueError(f"{self.source}: invalid label {label!r}")

        return {"complexity": label}


    def _majority(self, metadata: dict) -> dict:
        """
        Determine the majority vote for each case ID based on the answers from different models.
        
        Args:
            metadata (dict): A dictionary where keys are case IDs and values are lists of 
                answers from different models.
        
        Returns:
            dict: A dictionary where keys are case IDs and values are the majority vote
                for that case ID.
        """
        majority_votes = {}
        for case_id, answers in metadata.items():
            if len(answers) != 3:
                self._fail(f"expected 3 answers for {case_id}, got {len(answers)}")
                raise ValueError(f"{case_id}: expected 3 answers for {case_id}, got {len(answers)}")
            label, count = Counter(answers).most_common(1)[0]
            if count == 1:
                print_warning(f"{case_id}: three-way split {answers}, set to moderate")
                label = "moderate"
            majority_votes[case_id] = label
        
        return majority_votes


    def _reports(self) -> dict[str, Path]:
        """
        Scan the reports folder for optometry report .txt files and extract case IDs.

        Returns:
            dict[str, Path]: A dictionary mapping case IDs to the corresponding report file paths.
        """
        reports = {}
        for path in sorted(self.reports_folder.glob("*Optom*_Report.txt")):
            case_id = self._case_id(path, self._read(path))
            if case_id is None:
                continue
            if case_id in reports:
                self._fail(f"duplicate of {case_id}, skipped")
                continue
            reports[case_id] = path
        if not reports:
            raise ValueError(f"No optometry report .txt files in {self.reports_folder}")
        return reports


    def _case_id(self, path: Path, text: str) -> str | None:
        self.source = path.name
        from_name = self.filename_id.match(path.name)
        from_text = self.text_id.match(text)
        if from_name is None or from_text is None:
            return self._fail(
                f"case ID not found (in filename: {from_name is not None}, "
                f"on line 1: {from_text is not None})"
            )
        name_number, text_number = int(from_name.group(1)), int(from_text.group(1))
        if name_number != text_number:
            return self._fail(
                f"filename says case {name_number} but line 1 says case {text_number}"
            )
        return f"Case_{name_number:03d}"


    def _read(self, path: Path) -> str:
        """
        Read the content of a file.

        Args:
            path (Path): The path to the file.

        Returns:
            str: The content of the file.
        """
        return path.read_text(encoding="utf-8-sig").replace(" ", " ")


    def _fail(self, message: str) -> None:
        self.cases_with_warnings.add(self.source)
        print_warning(f"{self.source}: {message}")


if __name__ == "__main__":
    ollama_dict = {
        "temperature": 0
    }
    extractor = LLMExtractor(
        reports_folder="Agents/data/90_Optometry_Inputs_txt",
        responses_folder="Agents/data/metadata/llm_responses_complexity",
        prompt_path="Agents/prompts/metadata.txt",
    )
    extractor.run(
        models=[
            OllamaClient(model_name = "qwen2.5:72b", container_name = "localhost", options=ollama_dict),
            OllamaClient(model_name = "mixtral:8x22b", container_name = "localhost", options=ollama_dict),
            OllamaClient(model_name = "llama3.3:70b", container_name = "localhost", options=ollama_dict),
        ],
        overwrite=False,
    )

    extractor.analyse("Agents/data/metadata/90_Optometry_llm_metadata_complexity.json")