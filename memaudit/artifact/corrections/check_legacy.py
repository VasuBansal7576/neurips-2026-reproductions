"""Optional overlap check against an extracted Afterwrite research dataset."""
import argparse
import json
from collections import Counter
from pathlib import Path

from cases import ARMS, SIZE, identity, materialize, read


def main(dataset):
    original, current = set(), set()
    old_ticks = Counter()
    for split in ("development", "grouped", "transfer", "recovery"):
        with (dataset / "data" / ("streams-" + split + ".jsonl")).open() as f:
            for record in map(json.loads, f):
                base = {item["key"]: item["route"] for item in record["base"]}
                events = [{k: e[k] for k in ("key", "route", "version")}
                          if e["kind"] == "change" else e["kind"] for e in record["events"]]
                fingerprint = identity({"base": base, "events": events})
                if fingerprint in original or fingerprint != record["stream_id"]:
                    raise ValueError("legacy source duplicate or integrity error")
                original.add(fingerprint)
                old_ticks[events.count("tick")] += 1
    for partition in SIZE:
        for line in read(partition):
            for arm in ARMS:
                events = []
                for batch in materialize(line, arm)["inbox"]:
                    events.extend(dict(key=k, version=n, route=v) for k, n, v in batch)
                    events.append("tick")
                current.add(identity({"base": {}, "events": events}))
    print("Existing unique canonical streams", len(original), "by ticks", dict(old_ticks))
    print("New unique four-tick inboxes without budgets or issue ledger", len(current))
    print("Exact cross-suite overlap", len(current & original))
    if (len(original), len(current), len(current & original)) != (3091, 392, 0):
        raise ValueError("check suite versions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    main(parser.parse_args().dataset)
