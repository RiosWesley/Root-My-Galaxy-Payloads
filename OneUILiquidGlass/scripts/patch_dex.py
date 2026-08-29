#!/usr/bin/env python3
"""Binary patcher for the user-supplied One UI Liquid Glass APK.

Modes:
  notify  - reproduces the tested notification-only v0.3 behavior.
  unified - keeps the original Quick Settings hooks and also installs notifications.

The original APK is intentionally not embedded in this source tree.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import zlib
from pathlib import Path

SYSTEMUI = "Ldev/codex/oneuiliveblur/SystemUiLiquidGlass;"
ENTRY = "Ldev/codex/oneuiliveblur/LiquidGlassModule;"


class Dex:
    def __init__(self, data: bytes):
        self.data = bytearray(data)
        if self.data[:4] != b"dex\n":
            raise ValueError("not a DEX file")
        self.string_ids_size = self.u32(56)
        self.string_ids_off = self.u32(60)
        self.type_ids_size = self.u32(64)
        self.type_ids_off = self.u32(68)
        self.method_ids_size = self.u32(88)
        self.method_ids_off = self.u32(92)
        self.class_defs_size = self.u32(96)
        self.class_defs_off = self.u32(100)
        self._strings: dict[int, str] = {}
        self._types: dict[int, str] = {}
        self._method_code = self._build_method_code_map()

    def u16(self, off: int) -> int:
        return struct.unpack_from("<H", self.data, off)[0]

    def u32(self, off: int) -> int:
        return struct.unpack_from("<I", self.data, off)[0]

    def put_u16(self, off: int, value: int) -> None:
        struct.pack_into("<H", self.data, off, value)

    def uleb(self, off: int) -> tuple[int, int]:
        value = 0
        shift = 0
        i = 0
        while True:
            c = self.data[off + i]
            value |= (c & 0x7F) << shift
            i += 1
            if not (c & 0x80):
                return value, i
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
        if idx not in self._types:
            self._types[idx] = self.string(self.u32(self.type_ids_off + idx * 4))
        return self._types[idx]

    def method_id(self, idx: int) -> tuple[int, int, int]:
        return struct.unpack_from("<HHI", self.data, self.method_ids_off + idx * 8)

    def method_name(self, idx: int) -> str:
        return self.string(self.method_id(idx)[2])

    def method_class(self, idx: int) -> str:
        return self.type(self.method_id(idx)[0])

    def method_index(self, class_desc: str, name: str) -> int:
        found = [i for i in range(self.method_ids_size)
                 if self.method_class(i) == class_desc and self.method_name(i) == name]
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
                v, n = self.uleb(p)
                sizes.append(v)
                p += n
            for count in sizes[:2]:
                idx = 0
                for _ in range(count):
                    d, n = self.uleb(p); p += n; idx += d
                    _, n = self.uleb(p); p += n
            for count in sizes[2:]:
                idx = 0
                for _ in range(count):
                    d, n = self.uleb(p); p += n; idx += d
                    _, n = self.uleb(p); p += n
                    code_off, n = self.uleb(p); p += n
                    out[idx] = code_off
        return out

    def code_off(self, method_idx: int) -> int:
        off = self._method_code.get(method_idx, 0)
        if not off:
            raise ValueError(f"method {method_idx:#x} has no code")
        return off

    def code_units(self, method_idx: int) -> list[int]:
        off = self.code_off(method_idx)
        size = self.u32(off + 12)
        return list(struct.unpack_from("<" + "H" * size, self.data, off + 16))

    def write_code_units(self, method_idx: int, units: list[int]) -> None:
        off = self.code_off(method_idx)
        size = self.u32(off + 12)
        if len(units) != size:
            raise ValueError(f"code unit size mismatch: {len(units)} != {size}")
        struct.pack_into("<" + "H" * size, self.data, off + 16, *units)

    def patch_boolean_false(self, class_desc: str, name: str) -> None:
        idx = self.method_index(class_desc, name)
        units = self.code_units(idx)
        units[:] = [0x0012, 0x000F] + [0x0000] * (len(units) - 2)
        self.write_code_units(idx, units)

    def patch_lambda_target(self, lambda_name: str, target_name: str | None) -> None:
        idx = self.method_index(SYSTEMUI, lambda_name)
        units = self.code_units(idx)
        if len(units) != 4:
            raise ValueError(f"unexpected {lambda_name} size: {len(units)}")
        if target_name is None:
            units[:] = [0x000E, 0x0000, 0x0000, 0x0000]
        else:
            target = self.method_index(SYSTEMUI, target_name)
            units[:] = [0x1071, target, 0x0000, 0x000E]
        self.write_code_units(idx, units)

    def patch_entrypoint_unified(self) -> None:
        idx = self.method_index(ENTRY, "handleLoadPackage")
        code = self.code_off(idx)
        units = self.code_units(idx)
        if len(units) != 40:
            raise ValueError(f"unexpected handleLoadPackage size: {len(units)}")

        hook_notifications = self.method_index(SYSTEMUI, "hookNotifications")
        hook_text = self.method_index(SYSTEMUI, "hookNotificationText")
        xposed_log_throwable = units[0x25]

        replacement = [
            0x1071, hook_notifications, 0x0001,
            0x1071, hook_text,          0x0001,
            0x000E,
            0x010D,
            0x1071, xposed_log_throwable, 0x0001,
            0x000E,
        ]
        units[0x10:0x10 + len(replacement)] = replacement
        for i in range(0x10 + len(replacement), len(units)):
            units[i] = 0x0000
        self.write_code_units(idx, units)

        insns_size = self.u32(code + 12)
        tries_size = self.u16(code + 6)
        if tries_size != 1:
            raise ValueError(f"unexpected try count: {tries_size}")
        tries_off = code + 16 + insns_size * 2
        if insns_size & 1:
            tries_off += 2
        start_addr = self.u32(tries_off)
        handler_off = self.u16(tries_off + 6)
        if start_addr != 0x0B or handler_off != 1:
            raise ValueError("unexpected original try metadata")
        self.put_u16(tries_off + 4, 0x000B)
        handler_list = tries_off + 8
        if bytes(self.data[handler_list:handler_list + 3]) != b"\x01\x00\x11":
            raise ValueError("unexpected original catch handler encoding")
        self.data[handler_list + 2] = 0x17

    def finish(self) -> bytes:
        self.data[12:32] = hashlib.sha1(self.data[32:]).digest()
        struct.pack_into("<I", self.data, 8, zlib.adler32(self.data[12:]) & 0xFFFFFFFF)
        return bytes(self.data)


def patch(data: bytes, mode: str) -> bytes:
    dex = Dex(data)
    dex.patch_boolean_false(SYSTEMUI, "isExpandedGroupSummary")
    dex.patch_boolean_false(SYSTEMUI, "isChildOfCollapsedNotificationGroup")

    if mode == "notify":
        dex.patch_lambda_target("lambda$install$0", "hookNotifications")
        dex.patch_lambda_target("lambda$install$1", "hookNotificationText")
        for n in [2, 3, 4, 5, 6, 8]:
            dex.patch_lambda_target(f"lambda$install${n}", None)
    elif mode == "unified":
        dex.patch_entrypoint_unified()
    else:
        raise ValueError(mode)
    return dex.finish()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--mode", choices=["notify", "unified"], required=True)
    args = ap.parse_args()
    out = patch(Path(args.input).read_bytes(), args.mode)
    Path(args.output).write_bytes(out)
    print(f"wrote {args.output} ({len(out)} bytes), sha256={hashlib.sha256(out).hexdigest()}")


if __name__ == "__main__":
    main()
