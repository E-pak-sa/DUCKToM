"""Score DUCKToM JSONL predictions. Each prediction has id and answer fields."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from build_dataset import DATA, read_jsonl

LEADING = re.compile(r"^\s*(yes|no)\b", re.I)
FINAL = re.compile(r"Final answer:\s*(yes|no)\b", re.I)


def parse_answer(row, mode):
    if row.get("hit_limit") and mode == "cot":
        return None
    response = row.get("answer")
    if not isinstance(response, str):
        return None
    leading = LEADING.search(response)
    if mode == "direct":
        return leading[1].lower() if leading else None
    candidates = {match[1].lower() for match in FINAL.finditer(response)}
    if leading:
        candidates.add(leading[1].lower())
    return next(iter(candidates)) if len(candidates) == 1 else None


def score(gold, predictions, mode):
    totals = defaultdict(Counter)
    pairs = defaultdict(list)
    for row in gold:
        answer = parse_answer(predictions.get(row["id"], {}), mode)
        correct = answer == row["answer"].lower()
        totals[row["state"]].update(total=1, correct=int(correct), invalid=int(answer is None))
        pairs[row["pair_id"]].append((row["state"], row["question_form"], correct))
    result = {"by_state": totals, "missing": sum(row["id"] not in predictions for row in gold)}
    expected = {(state, form) for state in ("KU", "UU") for form in ("affirmative", "negative")}
    if all(len(values) == 4 and {(s, f) for s, f, _ in values} == expected for values in pairs.values()):
        result["joint"] = {
            "correct": sum(all(hit for _, _, hit in values) for values in pairs.values()),
            "total": len(pairs),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--mode", choices=("direct", "cot"), default="direct")
    parser.add_argument("--cot-subset", action="store_true", help="Select the paper's 148 basic-set prompts.")
    args = parser.parse_args()
    gold = read_jsonl(args.gold)
    if args.cot_subset:
        subset = set(json.loads((DATA / "cot_subset.json").read_text(encoding="utf-8"))["prompt_ids"])
        gold = [row for row in gold if row["id"] in subset]
        if len(gold) != len(subset):
            parser.error("The gold file must contain all 148 basic-set CoT prompt IDs.")
    ids = {row["id"] for row in gold}
    if not ids or len(ids) != len(gold):
        parser.error("Gold input must contain distinct prompt IDs.")
    predictions = {}
    for row in read_jsonl(args.predictions):
        key = row["id"]
        if key in predictions or key not in ids:
            parser.error(f"Duplicate or unknown prediction ID: {key}")
        predictions[key] = row
    print(json.dumps(score(gold, predictions, args.mode), indent=2))


if __name__ == "__main__":
    main()

