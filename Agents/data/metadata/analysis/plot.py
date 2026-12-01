from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


METADATA = "Agents/data/metadata/full_consolidated_metadata.json"
SPLIT = "Agents/data/metadata/train_test_split.csv"
FIGURES = Path("figures")

PHENOTYPES = {
    "Blur / reduced visual clarity (optical or media-related) phenotype": "Blur / visual clarity",
    "Central vision loss phenotype": "Central vision loss",
    "Peripheral field / spatial awareness loss phenotype": "Peripheral field loss",
    "Neuro-visual field loss phenotype": "Neuro-visual field loss",
    "Binocular / depth perception dysfunction phenotype": "Binocular / depth",
    "Fluctuating / variable visual function phenotype": "Fluctuating function",
    "Mixed falls-relevant visual impairment phenotype": "Mixed impairment",
}

# Ordered levels, mildest first. "not measured" sits outside the ramp in grey.
LEVELS = {
    "va_band": ["normal/mild", "moderate", "severe"],
    "contrast_band": ["normal", "mildly reduced", "reduced", "significantly reduced", "not measured"],
    "complexity": ["simple", "moderate", "complex"],
    "falls_risk_level": ["Low", "Moderate", "High"],
    "has_clinical_followup_section": [False, True],
    "stereo_testable": [True, False],
    "gender": ["Female", "Male"],
}
TITLES = {
    "primary_phenotype": "Primary phenotype",
    "va_band": "VA severity band",
    "contrast_band": "Contrast band",
    "complexity": "Clinical complexity",
    "falls_risk_level": "Falls risk level",
    "has_clinical_followup_section": "Clinical follow-up section",
    "stereo_testable": "Stereo testable",
    "gender": "Gender",
}

# Validated reference palette: one-hue ordinal blue ramp, grey for "not measured",
# and two categorical slots for development and test.
RAMP = {3: ["#84b9f3", "#2370cd", "#0e3d7e"], 4: ["#84b9f3", "#519ced", "#2370cd", "#0e3d7e"]}
NOT_MEASURED = "#b4b4b4"
DEVELOPMENT, TEST = "#257de0", "#f47230"
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": TEXT, "axes.titlesize": 10, "axes.titleweight": "bold",
})


def load(metadata_path: str | Path, split_path: str | Path) -> tuple[dict, dict[str, str]]:
    records = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    with Path(split_path).open(encoding="utf-8") as file:
        split = {row["case_id"]: row["split"] for row in csv.DictReader(file)}
    if set(split) != set(records):
        raise ValueError("case IDs in the split CSV do not match the metadata")
    return records, split


def level_colours(levels: list) -> list[str]:
    measured = [level for level in levels if level != "not measured"]
    return RAMP[len(measured)] + [NOT_MEASURED] * (len(levels) - len(measured))


def tidy(ax: plt.Axes) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def severity_by_phenotype(records: dict, output: Path) -> None:
    """
    Stacked counts of VA band, contrast band and complexity within each phenotype (all cases).
    """
    keys = ["va_band", "contrast_band", "complexity"]
    names = list(PHENOTYPES.values())[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6), sharey=True)
    for ax, key in zip(axes, keys):
        levels = LEVELS[key]
        left = [0] * len(names)
        for level, colour in zip(levels, level_colours(levels)):
            counts = [
                sum(r["primary_phenotype"] == p and r[key] == level for r in records.values())
                for p in list(PHENOTYPES)[::-1]
            ]
            bars = ax.barh(names, counts, left=left, color=colour, edgecolor="white", linewidth=1.5,
                           height=0.62, label=level)
            for bar, n in zip(bars, counts):
                if n >= 3:
                    dark = colour in ("#2370cd", "#0e3d7e")
                    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_y() + bar.get_height() / 2, n,
                            ha="center", va="center", fontsize=12, color="white" if dark else TEXT)
            left = [a + b for a, b in zip(left, counts)]
        ax.set_title(TITLES[key], loc="left", color=TEXT)
        ax.set_xlabel("Cases")
        tidy(ax)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False, fontsize=25)
    fig.tight_layout()
    fig.savefig(output, dpi=300, bbox_inches="tight")
    plt.close(fig)


def development_versus_test(records: dict, split: dict[str, str], output: Path) -> None:
    """
    Share of each level in the development and test sets, one panel per balance key.
    """
    keys = ["primary_phenotype", "va_band", "contrast_band", "complexity",
            "falls_risk_level", "has_clinical_followup_section", "stereo_testable", "gender"]
    groups = {name: [r for i, r in records.items() if split[i] == name] for name in ("development", "test")}
    fig, axes = plt.subplots(4, 2, figsize=(10, 11))
    for ax, key in zip(axes.flat, keys):
        levels = list(PHENOTYPES) if key == "primary_phenotype" else LEVELS[key]
        labels = [PHENOTYPES.get(l, str(l)) for l in levels][::-1]
        positions = range(len(levels))
        for offset, (name, colour) in zip((0.19, -0.19), (("development", DEVELOPMENT), ("test", TEST))):
            counts = Counter(r[key] for r in groups[name])
            shares = [100 * counts[l] / len(groups[name]) for l in levels][::-1]
            bars = ax.barh([p + offset for p in positions], shares, height=0.36, color=colour,
                           edgecolor="white", linewidth=1, label=f"{name.capitalize()} (n={len(groups[name])})")
            for bar, share in zip(bars, shares):
                ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height() / 2, f"{share:.0f}",
                        va="center", fontsize=7, color=MUTED)
        ax.set_yticks(list(positions), labels)
        ax.set_xlim(0, max(ax.get_xlim()[1], 10) * 1.12)
        ax.set_title(TITLES[key], loc="left", color=TEXT)
        tidy(ax)
    for ax in axes[-1]:
        ax.set_xlabel("Share of set (%)")
    handles, names = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.01))
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(output, dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    records, split = load(METADATA, SPLIT)
    severity_by_phenotype(records, FIGURES / "severity_by_phenotype.png")
    development_versus_test(records, split, FIGURES / "development_versus_test.png")
    print(f"figures written to {FIGURES}/")