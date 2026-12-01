from __future__ import annotations

import sys, os
sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import csv
import json
import math
import random
from collections import Counter
from pathlib import Path

from utils.output_message_format.output_colour import print_info, print_warning


SEED = 42
N_CANDIDATES = 10_000
TEST_SIZE = 30

# The 10 original development cases. They are never candidates for the test set.
ORIGINAL_IDS = [
    "Case_032", "Case_033", "Case_035", "Case_046", "Case_057",
    "Case_064", "Case_066", "Case_067", "Case_072", "Case_083",
]

# Within each phenotype, cases are ordered from most to least severe on these measures,
# in this order (the phenotype-specific hierarchy, limited to measures we extracted).
SEVERITY_ORDER = {
    "Blur / reduced visual clarity (optical or media-related) phenotype":
        ["presenting_va", "correction_gap", "contrast_loss", "better_eye_bcva", "interocular_difference"],
    "Central vision loss phenotype":
        ["better_eye_bcva", "contrast_loss", "stereo_loss"],
    "Peripheral field / spatial awareness loss phenotype":
        ["contrast_loss", "better_eye_bcva"],
    "Neuro-visual field loss phenotype":
        ["better_eye_bcva", "contrast_loss"],
    "Binocular / depth perception dysfunction phenotype":
        ["stereo_loss", "interocular_difference", "better_eye_bcva"],
    "Fluctuating / variable visual function phenotype":
        ["presenting_va", "contrast_loss"],
    "Mixed falls-relevant visual impairment phenotype":
        ["better_eye_bcva", "contrast_loss"],
}

# Keys whose category shares should match between the test and development sets.
BALANCE_KEYS = [
    "primary_phenotype", "va_band", "contrast_band", "complexity",
    "falls_risk_level", "has_clinical_followup_section", "gender", "stereo_testable",
]

# Every level of these keys with at least MIN_LEVEL_SIZE candidates must appear in the test set.
COVERAGE_KEYS = ["va_band", "contrast_band", "complexity", "falls_risk_level"]
MIN_LEVEL_SIZE = 3



def logmar(snellen: str) -> float:
    numerator, denominator = (float(part) for part in snellen.split("/"))
    return math.log10(denominator / numerator)


class DataSplitter:

    def __init__(self, metadata_path: str | Path, original_ids: list[str], seed: int) -> None:
        self.records = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
        self.original_ids = set(original_ids)
        self.seed = seed
        self.rng = random.Random(seed)
        self.candidates = sorted(set(self.records) - self.original_ids)
        self._check_records()
        self.ordered = self._order_within_phenotype()
        self.required = self._required_levels()


    def run(self, n_candidates: int) -> dict[str, set[str]]:
        """
        Pick the best test set for each approach. Both restart the random generator
        from the same seed.
        A: quotas and balance use the 90 new cases only.
        B: quotas and balance also count the 10 original cases, which are in development.

        Returns:
            dict: {"A": test IDs, "B": test IDs}
        """
        return {
            "A": self._best(n_candidates, include_original=False),
            "B": self._best(n_candidates, include_original=True),
        }


    def development(self, test: set[str], include_original: bool = True) -> set[str]:
        dev = set(self.candidates) - test
        return dev | self.original_ids if include_original else dev


    def score(self, test: set[str], dev: set[str]) -> float:
        """
        Mean, over BALANCE_KEYS, of the total variation distance between the
        category shares of the test and development sets (0 means identical shares).
        """
        return sum(self.distance(key, test, dev) for key in BALANCE_KEYS) / len(BALANCE_KEYS)


    def distance(self, key: str, test: set[str], dev: set[str]) -> float:
        test_counts, dev_counts = self._counts(key, test), self._counts(key, dev)
        test_n, dev_n = sum(test_counts.values()), sum(dev_counts.values())
        levels = set(test_counts) | set(dev_counts)
        return sum(abs(test_counts[l] / test_n - dev_counts[l] / dev_n) for l in levels) / 2


    def balance_table(self, test: set[str]) -> None:
        dev = self.development(test)
        for key in BALANCE_KEYS:
            dev_counts, test_counts = self._counts(key, dev), self._counts(key, test)
            print_info(f"{key} (development {len(dev)}, test {len(test)})")
            for level in sorted(set(dev_counts) | set(test_counts), key=str):
                print(f"    {str(level):<75} {dev_counts[level]:>3} | {test_counts[level]:>3}")
        for name, ids in (("development", dev), ("test", test)):
            ages = [self.records[i]["age"] for i in ids]
            print_info(f"mean age, {name}: {sum(ages) / len(ages):.1f}")


    def write_csv(self, test: set[str], output: str | Path) -> None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        columns = ["primary_phenotype", "va_band", "contrast_band", "complexity"]
        with output.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["case_id", "split", "cohort", *columns])
            for case_id in sorted(self.records):
                writer.writerow([
                    case_id,
                    "test" if case_id in test else "development",
                    "original_10" if case_id in self.original_ids else "new_90",
                    *(self.records[case_id][column] for column in columns),
                ])


    def _best(self, n_candidates: int, include_original: bool) -> set[str]:
        self.rng = random.Random(self.seed)
        best, best_score = None, math.inf
        for _ in range(n_candidates):
            test = self._draw(include_original)
            dev = self.development(test, include_original)
            if not self._valid(test, dev):
                continue
            score = self.score(test, dev)
            if score < best_score:
                best, best_score = test, score
        if best is None:
            raise ValueError("no candidate split met the coverage rules")
        return best


    def _draw(self, include_original: bool) -> set[str]:
        """
        One candidate test set: split each phenotype's severity-ordered list into
        as many consecutive groups as its test quota, and take one case per group.
        """
        test = set()
        for phenotype, quota in self._quotas(include_original).items():
            for group in self._chunks(self.ordered[phenotype], quota):
                test.add(self.rng.choice(group))
        return test


    def _quotas(self, include_original: bool) -> dict[str, int]:
        """
        Test cases per phenotype in proportion to its share of the population
        (the 90 new cases, or all 100), by largest remainder. Ties between equal
        remainders are broken at random, so they vary by draw.
        """
        population = self.development(set(), include_original)
        counts = self._counts("primary_phenotype", population)
        exact = {p: counts[p] * TEST_SIZE / len(population) for p in self.ordered}
        quotas = {p: math.floor(share) for p, share in exact.items()}
        spare = TEST_SIZE - sum(quotas.values())
        by_remainder = sorted(exact, key=lambda p: (exact[p] - quotas[p], self.rng.random()), reverse=True)
        for phenotype in by_remainder[:spare]:
            quotas[phenotype] += 1
        return quotas


    def _chunks(self, ids: list[str], n: int) -> list[list[str]]:
        size, extra = divmod(len(ids), n)
        chunks, start = [], 0
        for index in range(n):
            end = start + size + (1 if index < extra else 0)
            chunks.append(ids[start:end])
            start = end
        return chunks


    def _valid(self, test: set[str], dev: set[str]) -> bool:
        if len(test) != TEST_SIZE:
            raise ValueError(f"candidate has {len(test)} test cases, expected {TEST_SIZE}")
        for key, levels in self.required.items():
            if not levels <= set(self._counts(key, test)):
                return False
        # Every category in the test set must also appear in the development set.
        for key in BALANCE_KEYS:
            if not set(self._counts(key, test)) <= set(self._counts(key, dev)):
                return False
        return True


    def _counts(self, key: str, ids: set[str]) -> Counter:
        return Counter(self.records[i][key] for i in ids)


    def _order_within_phenotype(self) -> dict[str, list[str]]:
        groups = {}
        for case_id in self.candidates:
            groups.setdefault(self.records[case_id]["primary_phenotype"], []).append(case_id)
        if set(groups) != set(SEVERITY_ORDER):
            raise ValueError(f"phenotypes do not match SEVERITY_ORDER: {sorted(groups)}")
        ordered = {}
        for phenotype, ids in groups.items():
            measures = {i: self._measures(i) for i in ids}
            keys = SEVERITY_ORDER[phenotype]
            # Most severe first; equal cases keep case ID order.
            ordered[phenotype] = sorted(ids, key=lambda i: ([-measures[i][k] for k in keys], i))
        return ordered


    def _measures(self, case_id: str) -> dict[str, float]:
        """
        Severity measures for one case, all oriented so that higher means worse.
        Contrast that was not measured, and untestable stereo, count as the worst.
        """
        record = self.records[case_id]
        right = logmar(record["best_corrected_va_od"])
        left = logmar(record["best_corrected_va_os"])
        pelli_robson = record["pelli_robson"]
        return {
            "presenting_va": record["habitual_logmar_ou"],
            "correction_gap": record["correction_gap_logmar"],
            "better_eye_bcva": logmar(record["best_corrected_va_better_eye"]),
            "interocular_difference": abs(right - left),
            "contrast_loss": math.inf if pelli_robson < 0 else -pelli_robson,
            "stereo_loss": record["stereo_arcsec"] if record["stereo_testable"] else math.inf,
        }


    def _required_levels(self) -> dict[str, set]:
        required = {}
        for key in COVERAGE_KEYS:
            counts = self._counts(key, set(self.candidates))
            required[key] = {level for level, n in counts.items() if n >= MIN_LEVEL_SIZE}
        return required


    def _check_records(self) -> None:
        missing = self.original_ids - set(self.records)
        if missing:
            raise ValueError(f"original cases not in metadata: {sorted(missing)}")
        keys = set(BALANCE_KEYS + ["age", "pelli_robson"])
        for case_id, record in self.records.items():
            absent = keys - set(record)
            if absent:
                raise ValueError(f"{case_id}: missing keys {sorted(absent)}")
            # -1.0 means not measured; its band must say so.
            if record["pelli_robson"] < 0 and record["contrast_band"] != "not measured":
                raise ValueError(f"{case_id}: Pelli-Robson not measured but band is '{record['contrast_band']}'")
        if len(self.candidates) != 90:
            print_warning(f"{len(self.candidates)} candidate cases, expected 90")


if __name__ == "__main__":
    splitter = DataSplitter(
        metadata_path="Agents/data/metadata/full_consolidated_metadata.json",
        original_ids=ORIGINAL_IDS,
        seed=SEED,
    )
    splits = splitter.run(N_CANDIDATES)

    for name, test in splits.items():
        own = splitter.score(test, splitter.development(test, name == "B"))
        full = splitter.score(test, splitter.development(test))
        print_info(f"{name}: score against own target {own:.4f}, against the 70-case development set {full:.4f}")
        print(f"    {sorted(test)}")
    overlap = splits["A"] & splits["B"]
    print_info(f"A and B share {len(overlap)} of {TEST_SIZE} test cases")

    # B is balanced against the development set that will actually be used (all 70 cases).
    final = splits["B"]
    splitter.balance_table(final)
    splitter.write_csv(final, "Agents/data/metadata/train_test_split.csv")
    print_info("split written to Agents/data/metadata/train_test_split.csv")