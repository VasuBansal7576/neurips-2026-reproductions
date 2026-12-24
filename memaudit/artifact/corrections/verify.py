"""Second replay using sets, strings and a history query. No writer/scorer imports."""
from collections import Counter

if not __debug__:
    raise RuntimeError("verification needs assertions. Run without -O.")


def ledger(batches, t):
    return {key: max((n, value) for batch in batches[:t] for k, n, value in batch if k == key)
            for key in "ABCD"}


def paired_inputs(arms, line):
    ref = arms["late"]
    q = line["roles"][-1]
    for arm, case in arms.items():
        if arm not in ("steady", "wide_steady", "far", "inverted_far"):
            assert case["issued"] == ref["issued"]
        if arm in ("wide", "low"):
            assert case["inbox"] == ref["inbox"]
        if arm in ("legal", "inverted", "wide_inverted"):
            assert all(Counter(map(tuple, a)) == Counter(map(tuple, b))
                       for a, b in zip(ref["inbox"], case["inbox"], strict=True))
        for t in range(1, 5):
            observed = ledger(case["inbox"], t)
            target = ledger(case["issued"], t)
            expected = [] if t != 3 or arm in ("steady", "wide_steady", "on_time") else [q]
            assert [k for k in target if target[k] != observed[k]] == expected
            if arm not in ("steady", "wide_steady"):
                assert target == ledger(ref["issued"], t)
        for k in "ABCD":
            versions = [v for batch in case["inbox"] for job, v, _ in batch if k == job]
            if "inverted" in arm and k != q:
                assert versions == [1, 2, 4, 3]
            else:
                assert versions == sorted(versions)
    for left, right in (("late", "far"), ("inverted", "inverted_far")):
        for clock in ("issued", "inbox"):
            changes = [(a, b) for x, y in zip(arms[left][clock], arms[right][clock], strict=True)
                       for a, b in zip(x, y, strict=True) if a != b]
            assert len(changes) == 1
            a, b = changes[0]
            assert a[:2] == b[:2] == [line["roles"][0], 3]
    for a, b in (("late", "steady"), ("wide", "wide_steady")):
        assert arms[a]["budget"] == arms[b]["budget"]
        assert arms[a]["inbox"][:3] == arms[b]["inbox"][:3]


def verify_run(case, name, rows):
    """Match every byte and action with a symbolic policy, then rescore separately."""
    assert len(rows) == len(case["budget"])
    tags, stops, store = {}, set(), {}
    meta = {"silent": 0, "compact": 1}.get(name, 4)
    before = ""
    for t, row in enumerate(rows, 1):
        b = case["budget"][t - 1]
        events = [None] + case["inbox"][t - 1]
        touched = set()
        writes = peak = 0
        for msg, state in zip(events, row["states"], strict=True):
            if msg and meta:
                k, version, value = msg
                accept = name in ("arrival", "compact") or version > tags.get(k, 0)
                if accept:
                    tags[k] = version
                    touched.add(k)
                    stops.discard(k)
                    if value is None:
                        stops.add(k)
                        store.pop(k, None)
                    else:
                        same = sum(ch == value[i] for i, ch in enumerate(store.get(k, "")))
                        if name != "fuzzy" or same < 3:
                            store[k] = value
            while 2 * len(store) + meta > b:
                pool = store.keys() - touched if name in ("recent", "priority") else set()
                del store[max(pool or store.keys())]
            if meta == 4:
                flags = []
                for k in "ABCD":
                    x = tags.get(k, 0) + (128 if k in touched else 0)
                    if k in tags:
                        x += 32 if k in stops else 96 if k in store else 64
                    flags.append(f"{x:02x}")
                text = "".join(flags)
            elif meta == 1:
                text = f"{sum(2 ** 'ABCD'.index(k) for k in store):02x}"
            else:
                text = ""
            text += "".join(store[k].lower() for k in sorted(store))
            assert text == state and len(text) <= 2 * b
            peak = max(peak, len(text) // 2)
            writes += sum(before[i:i + 2] != text[i:i + 2]
                          for i in range(0, max(len(before), len(text)), 2))
            before = text
        sent = {k: v for k, v in store.items()
                if name not in ("confirm", "priority") or k in touched}
        assert row["state"] == before and row["actions"] == sent
        assert (row["used"], row["peak"], row["edits"]) == (len(before) // 2, peak, writes)
        assert row["metadata"] == meta and row["tick"] == t and row["cap"] == b
        for clock in ("issued", "delivered"):
            truth = ledger(case["issued" if clock == "issued" else "inbox"], t)
            live = {k for k, (_, value) in truth.items() if value}
            dead = truth.keys() - live
            good = {k for k in live if sent.get(k) == truth[k][1]}
            bad = sent.keys() - good
            current = {k for k in truth if tags.get(k) == truth[k][0]} if meta == 4 else set()
            expected = dict(active=len(live), valid=len(good), stale=len(bad),
                            wrong=len(bad & live), revoked=len(bad & dead),
                            abstain=4 - len(sent), miss=len(live - sent.keys()),
                            withheld=len(dead - sent.keys()), tags=len(current),
                            saved=sum(store.get(k) == truth[k][1] for k in live),
                            stops=len(dead & stops & current))
            assert row[clock] == expected
            if clock == "delivered":
                ceiling = min(len(live), (b - meta) // 2) if meta else 0
                assert row["ceiling"] == ceiling >= len(good)
                assert expected["saved"] <= ceiling


def same_prefix(runs):
    for a, b in (("late", "steady"), ("wide", "wide_steady")):
        for p in runs[a]:
            for left, right in zip(runs[a][p][:3], runs[b][p][:3], strict=True):
                assert {k: v for k, v in left.items() if k != "issued"} == {
                    k: v for k, v in right.items() if k != "issued"}
    for arm, policies in runs.items():
        for a, b in (("version", "confirm"), ("recent", "priority")):
            assert [r["states"] for r in policies[a]] == [r["states"] for r in policies[b]]
        if "inverted" not in arm:
            assert policies["arrival"] == policies["version"]
        for row in policies["silent"]:
            assert row["issued"]["valid"] == row["issued"]["stale"] == row["used"] == 0
