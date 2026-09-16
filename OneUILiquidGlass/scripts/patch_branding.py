#!/usr/bin/env python3
"""Patch equal-length resource strings used by the notification-only flavor."""
from __future__ import annotations
import argparse
from pathlib import Path

OLD_PACKAGE = "dev.codex.oneuiliquidglass"
NEW_PACKAGE = "dev.codex.oneuinotifyglass"
OLD_LABEL = "One UI Liquid Glass"
NEW_LABEL = "One UI Notify Glass"


def replace_exact(data: bytes, old: bytes, new: bytes, minimum: int = 1) -> bytes:
    if len(old) != len(new):
        raise ValueError("replacement must keep the binary resource size unchanged")
    count = data.count(old)
    if count < minimum:
        raise ValueError(f"expected at least {minimum} occurrence(s) of {old!r}, got {count}")
    return data.replace(old, new)


def patch_manifest(data: bytes) -> bytes:
    return replace_exact(data, OLD_PACKAGE.encode("utf-16le"), NEW_PACKAGE.encode("utf-16le"))


def patch_resources(data: bytes) -> bytes:
    data = replace_exact(data, OLD_LABEL.encode(), NEW_LABEL.encode())
    data = replace_exact(data, OLD_PACKAGE.encode("utf-16le"), NEW_PACKAGE.encode("utf-16le"))
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("resources")
    args = ap.parse_args()
    mp = Path(args.manifest)
    rp = Path(args.resources)
    mp.write_bytes(patch_manifest(mp.read_bytes()))
    rp.write_bytes(patch_resources(rp.read_bytes()))


if __name__ == "__main__":
    main()
