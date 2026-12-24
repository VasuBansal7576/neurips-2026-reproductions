"""Minimal callback example. Reserve a single route for job A. Always hold B, C, D.

Byte zero is the highest A revision. Two optional bytes hold its tray.
A stop leaves just the version behind. No module-level mutable state.
"""


def write(blob, budget, event):
    if event is None or event[0] != "A":
        return blob
    _, version, tray = event
    if blob and blob[0] >= version:
        return blob
    return bytes([version]) + (bytes.fromhex(tray) if tray else b"")


def read(blob):
    if len(blob) != 3:
        return {}
    return {"A": blob[1:].hex().upper()}
