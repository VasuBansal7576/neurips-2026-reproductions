"""A small, offline display fixture from the first *development* lineage."""
import gzip
import json

from cases import ARMS, KEYS, encoded, materialize, read
from memory import POLICIES, SAVED, STOP, MISSING, Policy, decode
from verify import ledger


def display_bytes(dev_bytes):
    line = read("dev")[0]
    assert line["seed"] == 31008
    sample = {"seed": line["seed"], "arms": {}}
    for name in ARMS:
        case = materialize(line, name)
        sample["arms"][name] = {"case": case, "ledgers": [
            {kind: ledger(case[kind], t) for kind in ("inbox", "issued")} for t in range(1, 5)
        ], "runs": {p: [] for p in POLICIES}}
    for raw in gzip.decompress(dev_bytes).splitlines():
        row = json.loads(raw)
        if row["seed"] != line["seed"]:
            continue
        group = sample["arms"][row["arm"]]
        policy = row["policy"]
        states = decode(bytes.fromhex(row["state"]), Policy(policy).codec)
        entries = {}
        for k, entry in zip(KEYS, states, strict=True):
            entries[k] = dict(revision=entry.version, fresh=entry.touched,
                              value={SAVED: entry.tray, STOP: "Stopped",
                                     MISSING: "No tray"}.get(entry.status, "Empty"))
        group["runs"][policy].append(dict(
            entries=entries, actions=row["actions"], bytes=row["used"], peak=row["peak"],
            edits=row["edits"], overhead=row["metadata"], state=row["state"],
            valid=row["issued"]["valid"], stale=row["issued"]["stale"],
            held=row["issued"]["abstain"], inbox_stale=row["delivered"]["stale"]))
    for arm in sample["arms"].values():
        assert all(len(seq) == 4 for seq in arm["runs"].values())
    source = sample["arms"]
    assert source["wide"]["runs"]["version"][2]["actions"]["B"] == "2343"
    assert source["wide_steady"]["runs"]["version"][2]["actions"]["B"] == "2343"
    assert source["wide"]["ledgers"][2]["issued"]["B"] == (3, None)
    assert source["wide_steady"]["ledgers"][2]["issued"]["B"] == (2, "2343")
    assert source["wide"]["runs"]["fuzzy"][2]["actions"]["D"] == "D44C"
    assert source["wide"]["runs"]["version"][2]["actions"]["D"] == "D442"
    return ("const demo = " + encoded(sample) + ";\n").encode()
