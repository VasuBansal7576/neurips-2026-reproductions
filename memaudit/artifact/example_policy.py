"""Trusted integration example. A small coalescing writer and reader."""

from replay import Store


def store(state, event, base, cap):
    rows = [r for r in state.items if r.key != event.key] + [event]
    while cap.cost(Store(tuple(rows))) > cap.slots:
        del rows[0]
    return Store(tuple(rows))


def act(state, base, cap):
    result = dict(base)
    for r in state.items:
        if r.route is None:
            result.pop(r.key, None)
        else:
            result[r.key] = r.route
    return result
