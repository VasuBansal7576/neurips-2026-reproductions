"""Paid binary stores for four recurring jobs. No model, network or external state."""
from dataclasses import dataclass
from typing import NamedTuple

from cases import KEYS, hamming

POLICIES = ("silent", "compact", "arrival", "version", "fuzzy", "confirm",
            "recent", "priority")
EMPTY, STOP, MISSING, SAVED = range(4)


class Entry(NamedTuple):
    version: int = 0
    status: int = EMPTY
    touched: bool = False
    tray: str | None = None


def encode(entries, codec):
    """The address of a directory byte is the job's key. No trailing metadata."""
    if codec == "zero":
        return b""
    if codec == "bitmap":
        header = bytes([sum(1 << i for i, entry in enumerate(entries) if entry.tray)])
    else:
        header = bytes((e.touched << 7) | (e.status << 5) | e.version for e in entries)
    return header + b"".join(bytes.fromhex(e.tray) for e in entries if e.tray)


def decode(blob, codec):
    if codec == "zero":
        if blob:
            raise ValueError("unexpected state")
        return [Entry()] * 4
    width = 1 if codec == "bitmap" else 4
    if len(blob) < width or (width == 1 and blob[0] >= 16):
        raise ValueError("bad header")
    entries = []
    cursor = width
    for i in range(4):
        if codec == "bitmap":
            version, touched = 0, False
            status = SAVED if blob[0] & (1 << i) else EMPTY
        else:
            version, status, touched = blob[i] & 31, (blob[i] >> 5) & 3, bool(blob[i] & 128)
            if (version == 0) != (status == EMPTY) or (touched and not version):
                raise ValueError("invalid revision or receipt")
        tray = None
        if status == SAVED:
            tray = blob[cursor:cursor + 2].hex().upper()
            cursor += 2
        entries.append(Entry(version, status, touched, tray))
    if cursor != len(blob):
        raise ValueError("wrong number of tray bytes")
    return entries


@dataclass(frozen=True)
class Policy:
    name: str

    def __post_init__(self):
        if self.name not in POLICIES:
            raise ValueError("unknown policy")

    @property
    def codec(self):
        return {"compact": "bitmap", "silent": "zero"}.get(self.name, "directory")

    @property
    def metadata(self):
        return {"bitmap": 1, "zero": 0, "directory": 4}[self.codec]

    def write(self, blob, budget, event):
        """None starts a new window. All other calls deliver one immutable event."""
        if self.name == "silent":
            return b""
        if budget < self.metadata:
            raise ValueError("insufficient space for header")
        if not blob:
            if event is not None:
                raise ValueError("missing initial window")
            blob = bytes(self.metadata)
        state = decode(blob, self.codec)
        if event is None:
            state = [e._replace(touched=False) for e in state]
        else:
            key, version, tray = event
            i = KEYS.index(key)
            old = state[i]
            if self.name not in ("arrival", "compact") and version <= old.version:
                return blob
            if self.name == "fuzzy" and tray and old.tray and hamming(tray, old.tray) <= 1:
                tray = old.tray
            state[i] = Entry(version, SAVED if tray else STOP, True, tray)

        # Sorting affects eviction, never the physical order of the stored bytes.
        live = [i for i, e in enumerate(state) if e.tray]
        if self.name in ("recent", "priority"):
            live.sort(key=lambda i: (not state[i].touched, i))
        for i in live[(budget - self.metadata) // 2:]:
            state[i] = state[i]._replace(status=MISSING, tray=None)
        return encode(state, self.codec)

    def read(self, blob):
        require_touch = self.name in ("confirm", "priority")
        return {k: e.tray for k, e in zip(KEYS, decode(blob, self.codec), strict=True)
                if e.tray is not None and (e.touched or not require_touch)}
