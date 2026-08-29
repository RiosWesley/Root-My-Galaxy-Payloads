#!/usr/bin/env python3
"""Geometry patch for the unified One UI Liquid Glass build.

Apply after `patch_dex.py --mode unified`.

Fixes:
- restores real expanded-group detection;
- keeps Liquid Glass enabled for expanded group summaries;
- normalizes static notification width to NotificationBackgroundView.getWidth();
- ignores Samsung mBgWidth recentering, which varies by layout type;
- replaces the half-height capsule fallback with RoundableState / 28dp fallback.

The script needs the already-unified classes.dex and the untouched upstream
classes.dex so the original `isExpandedGroupSummary` implementation can be
restored byte-for-byte.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import zlib
from pathlib import Path

SYSTEMUI = "Ldev/codex/oneuiliveblur/SystemUiLiquidGlass;"
HOOK6 = "Ldev/codex/oneuiliveblur/SystemUiLiquidGlass$6;"


class Dex:
    def __init__(self, data: bytes):
        self.data = bytearray(data)
        if self.data[:4] != b"dex\n":
            raise ValueError("not a DEX file")
        self.string_ids_off = self.u32(60)
        self.type_ids_off = self.u32(68)
        self.method_ids_size = self.u32(88)
        self.method_ids_off = self.u32(92)
        self.class_defs_size = self.u32(96)
        self.class_defs_off = self.u32(100)
        self._strings: dict[int, str] = {}
        self._method_code = self._build_method_code_map()

    def u16(self, off: int) -> int:
        return struct.unpack_from("<H", self.data, off)[0]

    def u32(self, off: int) -> int:
        return struct.unpack_from("<I", self.data, off)[0]

    def uleb(self, off: int) -> tuple[int, int]:
        value = 0
        shift = 0
        size = 0
        while True:
            c = self.data[off + size]
            value |= (c & 0x7F) << shift
            size += 1
            if not (c & 0x80):
                return value, size
            shift += 7

    def string(self, idx: int) -> str:
        if idx in self._strings:
            return self._strings[idx]
        off = self.u32(self.string_ids_off + idx * 4)
        _, n = self.uleb(off)
        start = off + n
        end = self.data.index(0, start)
        value = bytes(self.data[start:end]).decode("utf-8", "replace")
        self._strings[idx] = value
        return value

    def type(self, idx: int) -> str:
        return self.string(self.u32(self.type_ids_off + idx * 4))

    def method_id(self, idx: int) -> tuple[int, int, int]:
        return struct.unpack_from("<HHI", self.data, self.method_ids_off + idx * 8)

    def method_identity(self, idx: int) -> tuple[str, str]:
        class_idx, _, name_idx = self.method_id(idx)
        return self.type(class_idx), self.string(name_idx)

    def method_index(self, class_desc: str, name: str) -> int:
        found = [
            i for i in range(self.method_ids_size)
            if self.method_identity(i) == (class_desc, name)
        ]
        if len(found) != 1:
            raise ValueError(f"expected one {class_desc}->{name}, got {found}")
        return found[0]

    def _build_method_code_map(self) -> dict[int, int]:
        out: dict[int, int] = {}
        for c in range(self.class_defs_size):
            class_def = self.class_defs_off + c * 32
            class_data_off = self.u32(class_def + 24)
            if not class_data_off:
                continue
            p = class_data_off
            sizes = []
            for _ in range(4):
                value, n = self.uleb(p)
                sizes.append(value)
                p += n
            for count in sizes[:2]:
                idx = 0
                for _ in range(count):
                    delta, n = self.uleb(p)
                    p += n
                    idx += delta
                    _, n = self.uleb(p)
                    p += n
            for count in sizes[2:]:
                idx = 0
                for _ in range(count):
                    delta, n = self.uleb(p)
                    p += n
                    idx += delta
                    _, n = self.uleb(p)
                    p += n
                    code_off, n = self.uleb(p)
                    p += n
                    out[idx] = code_off
        return out

    def code_units(self, method_idx: int) -> list[int]:
        code = self._method_code[method_idx]
        size = self.u32(code + 12)
        return list(struct.unpack_from("<" + "H" * size, self.data, code + 16))

    def write_code_units(self, method_idx: int, units: list[int]) -> None:
        code = self._method_code[method_idx]
        size = self.u32(code + 12)
        if len(units) != size:
            raise ValueError("code-unit count changed")
        struct.pack_into("<" + "H" * size, self.data, code + 16, *units)

    def finish(self) -> bytes:
        self.data[12:32] = hashlib.sha1(self.data[32:]).digest()
        struct.pack_into("<I", self.data, 8, zlib.adler32(self.data[12:]) & 0xFFFFFFFF)
        return bytes(self.data)


def patch(unified: bytes, upstream: bytes) -> bytes:
    dex = Dex(unified)
    original = Dex(upstream)

    # Restore the upstream expanded-group detector. Earlier notification-only
    # builds forced it to false to avoid suppressing grouped backgrounds.
    method = dex.method_index(SYSTEMUI, "isExpandedGroupSummary")
    original_method = original.method_index(SYSTEMUI, "isExpandedGroupSummary")
    dex.write_code_units(method, original.code_units(original_method))

    # Keep drawing the expanded summary, but let geometry code know it really
    # is expanded. The original hook would unregister it here.
    hook = dex.method_index(HOOK6, "beforeHookedMethod")
    units = dex.code_units(hook)
    if units[0x4F:0x51] != [0x0038, 0x000C]:
        raise ValueError("unexpected expanded-summary branch")
    units[0x4F:0x51] = [0x0029, 0x000C]  # goto/16 0x005b
    dex.write_code_units(hook, units)

    update = dex.method_index(SYSTEMUI, "updateNotificationGlass")
    units = dex.code_units(update)

    # Static width = actual NotificationBackgroundView width. Samsung's
    # mActualWidth differs between conversation/group/custom layouts.
    if units[0x39] != 0x031A:
        raise ValueError("unexpected mActualWidth block")
    units[0x39:0x3F] = [0x2301, 0, 0, 0, 0, 0]  # move v3, v2

    # Remove mBgWidth center-cropping. Expand-animation width remains intact.
    if units[0x99] != 0x031A:
        raise ValueError("unexpected mBgWidth block")
    units[0x99:0xA7] = [0] * 0x0E

    nearest = dex.method_index(SYSTEMUI, "nearestNotificationRow")
    max_radius = dex.method_index(SYSTEMUI, "notificationMaxRadius")
    uniform = dex.method_index(SYSTEMUI, "uniformRadii")
    math_min_int = 0xBD6D  # java.lang.Math.min(II)I in this upstream DEX

    # Missing radii used to fall back to min(width,height)/2, producing pills.
    # Use RoundableState when available and the module's 28dp Samsung fallback.
    if units[0x120:0x122] != [0x0039, 0x0026]:
        raise ValueError("unexpected radius fallback block")
    replacement = [
        0x1071, nearest, 0x0001,          # nearestNotificationRow(v1)
        0x000C,                           # move-result-object v0
        0x0691, 0x0204,                   # width = right - left
        0x0791, 0x0305,                   # height = bottom - top
        0x2071, math_min_int, 0x0076,     # Math.min(width, height)
        0x060A,
        0x6682,                           # int-to-float v6, v6
        0x0715, 0x3F00,                   # v7 = 0.5f
        0x76C8,                           # half-dimension cap
        0x3071, max_radius, 0x06C0,       # notificationMaxRadius(row,null,cap)
        0x060A,
        0x1071, uniform, 0x0006,          # uniformRadii(radius)
        0x060C,
        0x0F28,                           # goto 0x0147
    ]
    start, end = 0x120, 0x146
    units[start:end] = replacement + [0] * ((end - start) - len(replacement))
    dex.write_code_units(update, units)
    return dex.finish()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("unified_dex")
    parser.add_argument("upstream_dex")
    parser.add_argument("output")
    args = parser.parse_args()
    result = patch(
        Path(args.unified_dex).read_bytes(),
        Path(args.upstream_dex).read_bytes(),
    )
    Path(args.output).write_bytes(result)
    print(f"sha256={hashlib.sha256(result).hexdigest()}")


if __name__ == "__main__":
    main()
