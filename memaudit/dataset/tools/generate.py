"""Causal two-wave task generator. Keep streams paired across interventions."""

from random import Random


def generate(seed, n, order, noise):
    r = Random(seed)
    base = {f"job{i}": f"initial{i}" for i in range(8)}
    keys = r.sample(list(base), 8)
    # Draw all transitions before taking prefixes. Keep the same final intent
    # across schedules and capacities, including no-distractor conditions.
    pairs = [(r.random() < 0.35, r.random() < 0.35) for _ in keys]
    events = []
    for wave in (1, 2):
        updates = [
            dict(
                key=k,
                version=wave,
                route=None if pairs[j][wave - 1] else f"{k}-route-{wave}",
            )
            for j, k in enumerate(keys[:n])
        ]
        noise_events = (
            [
                dict(key=f"extra{i}", version=1, route=f"target{i}")
                for i in range(4 * (wave - 1), 4 * wave)
            ]
            if noise
            else []
        )
        if order == "first":
            stream = noise_events + updates
        elif order == "last":
            stream = updates + noise_events
        elif order == "mix":
            stream = []
            while updates or noise_events:
                take = r.randrange(len(updates) + len(noise_events)) < len(updates)
                stream.append((updates if take else noise_events).pop(0))
        else:
            raise ValueError(order)
        events.extend(stream + ["tick"])
    return dict(base=base, events=events)
