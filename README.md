# DUCKToM

**Distinguishing Known and Unknown Unknowns from Multi-Party Dialogue**

DUCKToM evaluates whether a model can distinguish a participant who notices missing information (known unknown, **KU**) from a participant who believes an incomplete recap is complete (unknown unknown, **UU**). In both cases, some information was omitted.

| Set | Size | Controlled change |
| --- | ---: | --- |
| Basic | 222 excerpts, 1,776 prompts | The follow-up reply explicitly signals whether something was omitted. |
| Shared-ending | 36 excerpts, 72 pairs, 288 prompts | Within each pair, the recap changes and the final remark stays the same. |
| Basic-set CoT subset | 148 of the basic prompts | The same affirmative questions are used with direct and explanation prompts. |

For example, consider a speaker who ends with “We talked about Greece earlier.” A participant who received a recap about Bali learns that a topic was omitted. A participant who received a recap about Greece hears a familiar topic and still believes that the recap was complete.

## Build evaluation inputs

Requires Python 3.11 or later. The archive and reconstructed prompts are saved under `generated/`.

```sh
python scripts/build_dataset.py --download
```

For an existing archive, use `python scripts/build_dataset.py --archive path/to/fantom.tar.gz`. The build checks the upstream archive's SHA-256 against `data/source_manifest.json`. The released JSONL files contain FANToM IDs, the text added or changed for DUCKToM, and the questions and labels. The original FANToM dialogue prefix is retrieved from the official archive when the build runs.

## Score predictions

Ask the model each complete prompt using its `story` and `question`. Save JSONL responses with the generated answer under `answer` and the prompt's `id`.

```json
{"id":"fantom-6-0/recap-a/ending-a/affirmative","answer":"Yes"}
```

```sh
python scripts/score_predictions.py --gold generated/shared_ending.jsonl --predictions predictions.jsonl
```

The scorer reports KU and UU counts. Shared-ending joint accuracy credits a pair only when both states are answered correctly under both question forms. A missing or unparseable response counts as incorrect. For the paper's basic-set CoT subset, use the basic gold file with `--cot-subset` and use `--mode cot` for explanation responses. Set `hit_limit: true` when an explanation reaches the generation limit.

## Source and citation

DUCKToM is derived from [FANToM](https://github.com/skywalker023/fantom). See [NOTICE.md](NOTICE.md) for data provenance and intended use, and [CITATION.cff](CITATION.cff) for attribution.

