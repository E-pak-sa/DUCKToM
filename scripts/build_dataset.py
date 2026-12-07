"""Rebuild DUCKToM evaluation inputs from the official FANToM v1 archive."""

import argparse
import hashlib
import json
import shutil
import tarfile
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOURCE = json.loads((DATA / "source_manifest.json").read_text(encoding="utf-8"))
EXPECTED = {"basic": 1776, "shared_ending": 288}


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_source(archive, download):
    if download and not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        partial = archive.with_suffix(archive.suffix + ".part")
        with urlopen(SOURCE["url"], timeout=60) as response, partial.open("wb") as out:
            shutil.copyfileobj(response, out)
        verify_archive(partial)
        partial.replace(archive)
    verify_archive(archive)
    with tarfile.open(archive, "r:gz") as tar:
        with tar.extractfile(SOURCE["member"]) as stream:
            return {str(row["set_id"]): row for row in json.load(stream)}


def verify_archive(archive):
    with archive.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != SOURCE["sha256"]:
        raise ValueError(f"FANToM archive SHA-256 mismatch: {archive}")


def get_prefix(row, source):
    spec = row["source"]
    item = source[spec["set_id"]]
    if item["part_id"] != spec["part_id"] or item["conv_id"] != spec["conv_id"]:
        raise ValueError(f"Unexpected upstream identifiers for {spec['set_id']}")
    lines = item["short_context"].splitlines()
    count = spec["prefix_line_count"]
    if not 0 < count <= len(lines) or not lines[count - 1].startswith(row["target"] + ":"):
        raise ValueError(f"Unexpected joining turn for {spec['set_id']}")
    return "\n".join(lines[:count])


def basic_rows(source):
    for row in read_jsonl(DATA / "basic.jsonl"):
        metadata = {k: v for k, v in row.items() if k not in {"source", "added_lines"}}
        story = "\n".join([get_prefix(row, source), *row["added_lines"]])
        yield {**metadata, **row["source"], "story": story}


def shared_rows(source):
    for row in read_jsonl(DATA / "shared_ending.jsonl"):
        prefix = get_prefix(row, source)
        for state, recap in row["recaps"].items():
            story = "\n".join([prefix, recap, *row["shared_ending"]])
            for form, question in row["questions"].items():
                yield {
                    **row["source"],
                    "id": f"{row['variant_ids'][state]}/{form}",
                    "pair_id": row["pair_id"],
                    "target": row["target"],
                    "state": state,
                    "question_form": form,
                    "story": story,
                    "question": question,
                    "answer": row["answers"][state][form],
                }


def write_inputs(out_dir, name, examples):
    rows = list(examples)
    if len(rows) != EXPECTED[name] or len({row["id"] for row in rows}) != len(rows):
        raise ValueError(f"Unexpected row count or duplicate IDs in {name}")
    if name == "shared_ending":
        expected = {(state, form) for state in ("KU", "UU") for form in ("affirmative", "negative")}
        pairs = {}
        for row in rows:
            forms = pairs.setdefault(row["pair_id"], Counter())
            forms[row["state"], row["question_form"]] += 1
        if len(pairs) != 72 or any(set(forms) != expected or sum(forms.values()) != 4 for forms in pairs.values()):
            raise ValueError("Each shared-ending pair must contain all four distinct conditions")
    path = out_dir / f"{name}.jsonl"
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=stream)
    print(f"{name}: {len(rows)} prompts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "generated" / "fantom.tar.gz")
    parser.add_argument("--download", action="store_true", help="Fetch the official archive if it is absent.")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "generated")
    args = parser.parse_args()
    source = load_source(args.archive, args.download)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_inputs(args.out_dir, "basic", basic_rows(source))
    write_inputs(args.out_dir, "shared_ending", shared_rows(source))


if __name__ == "__main__":
    main()

