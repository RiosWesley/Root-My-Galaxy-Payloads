# SM-S928B / S928BXXU6ZZHL porting record

Port of the Galaxy S24 Ultra International firmware support to the
Root-My-Galaxy-Payloads project for Android 17 / One UI 9, derived from
zero off the `e3q-S928BXXS6DZF2` profile (see
`SM-S928B-S928BXXS6DZF2.md`). No full ZZHL ROM was available; the ZZHL
boot image was reconstructed from the full DZH2 AP plus the DZH2→ZZHL
OTA delta.

## Evidence

| Field | Value |
| --- | --- |
| Package model | `SM-S928B` (e3q) |
| AP/PDA package | `S928BXXU6ZZHL` |
| Android build ID | `CP2A.260605.016` |
| SDK / security patch | `37` / `2026-08-05` |
| Build fingerprint | `samsung/e3qxxx/e3q:17/CP2A.260605.016/S928BXXU6ZZHL:user/release-keys` |
| Kernel release | `6.1.162-android14-11-34343818-abS928BXXU6ZZHL` |
| Kernel build | `#1 SMP PREEMPT Fri Aug 28 02:24:19 UTC 2026` |

## Kernel chain

| Object | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| DZH2 source `boot.img` (from AP, LZ4) | 100,663,296 | `239097d6fd2eb4feaf0b7cf182b6d7945a1f29ba22f5279e094f4c60f90da97d` |
| OTA `boot.img.p` (BSDIFF40) | 2,999,759 | from `S24 Ultra DZH2-ZZHL.zip` |
| Reconstructed ZZHL `boot.img` | 100,663,296 | `8efd0e667e187510ce5b3f7f3d289953e02375492cfb0c470d097e959d683d1e` |
| ZZHL raw kernel payload | 38,140,416 | `ee5bf5269e356a863790181e4566439ae5d84c403f5949763b00f13caced73d3` |
| Recovered `vmlinux.elf` | 43,222,470 | base `0xffffffc008000000` |
| Extracted `vmlinux.btf` | 5,991,976 | `00f86d507632aa76102e8b7bf783fb778373529e2c5d88f9fa2e53aa7442bea0` |

Samsung's own updater-script hashes confirm the reconstruction direction:
source `14ff0a7827bdd0f6f74f6c5fd42957fbb0bf5573` (DZH2) → target
`93f8ffb988a13e33376638ac34bdc5842e5527ef` (ZZHL), both matched exactly.

## Symbol audit

All 19 required function/data symbols were recovered from the ZZHL
`vmlinux.elf` (103,784 unique symbols); every one moved vs DZF2
(6.1.145 → 6.1.162), e.g. `call_usermodehelper_exec_work 0xd3be0`,
`ashmem_fops 0x13e2e30`, `init_task 0x226f6c0`,
`sys_call_table 0x1160cd8`. Data values were verified against the raw
image: `nfulnl_logger.name` points at the single `"nfnetlink_log"`
string (`0x16ba43b`), the `boot_id` `.data` slot (`0x2396a98`) holds
the `sysctl_bootid` pointer, and `ashmem_miscs+0x10` resolves to a
`file_operations` whose members match the recovered ashmem functions.
The tracefs `sched_blocked_reason` ID is 106 (live-confirmed on the
device; offline: `20 + (0x221f160-0x221eeb0)/8`), and the idle-kworker
return address is `worker_thread+0xa0` (`0xdb39c`), confirmed both by
disassembly and by a device ftrace line in a panic log.

Every `pahole` layout used by the exploit (`task_struct`,
`file_operations` size `0x110`, `page`, `miscdevice.fops +0x10`,
`selinux_state.enforcing +0x0`, `rt_mutex_waiter`, `ctl_table`) is
byte-identical to DZF2. The P0 fingerprint generator was proven by
regenerating the DZF2 table byte-identical before generating the ZZHL
table with the same direct convention.

## Profile

`src/targets/e3q-S928BXXU6ZZHL/` contains the target header and the
fresh P0 fingerprint table. The header differs from the DZF2 profile
only in the build variant label, the build fingerprint, all 19 symbol
offsets, the logger/boot-ID slots, the worker caller offset, the probe
target (`0x23dc200`), and the `P0_FINGERPRINT_HEADER` path. Board-level
constants (`P0_KERNEL_PHYS_LOAD`, bank geometry, pselect shift) carry
over from DZF2.

## Payload build

Built with Android NDK r28 (`aarch64-linux-android35`, `-Oz`,
`APP_S928_STABLE_RACE=1`, same flags as the DZF2 stable build),
padded to 104,128 bytes:

```text
artifacts/e3q-S928BXXU6ZZHL/cve-2026-43499-app.so
size 104128
SHA-256 1a94250e281a14baeebe58dc7be36b1057c7df2798dd8f5d4dab228d6e7a5ba3
```

## KernelSU late-load module

KernelSU clean `v3.2.5` plus the repository Samsung
KDP/RKP/DEFEX patch (verified to apply cleanly), built in the DDK
container `ghcr.io/ylarod/ddk-min:android14-6.1-20260313` with the
exact target release and `CONFIG_KSU_SAMSUNG_NO_PATCH_TEXT=y`
(without it, the module attempts a live syscall-table write and the
device dies on the non-secure watchdog — confirmed via lastkmsg):

```text
vermagic: 6.1.162-android14-11-34343818-abS928BXXU6ZZHL SMP preempt mod_unload modversions aarch64
```

`check_symbol` passes against the recovered ZZHL `vmlinux.elf`. The
manual-relocation audit reports 202 undefined imports, 0 missing from
the target symbol table, an empty `__versions` section, and 0 CRC
mismatches. The module was stripped (`398,432` bytes), embedded in
`ksud` as the `android14-6.1_kernelsu.ko` asset, and `ksud` rebuilt
with NDK 28.2 (driver version 32525, matching Manager v3.2.5).

| File | Size (bytes) | Purpose |
| --- | ---: | --- |
| `kernelsu/android14-6.1_kernelsu-e3q-S928BXXU6ZZHL-kdp.ko` | 398,432 | exact-release no-patch-text module |
| `kernelsu/ksud-e3q-S928BXXU6ZZHL-kdp` | 4,748,528 | late-load binary embedding the module |

```text
android14-6.1_kernelsu-e3q-S928BXXU6ZZHL-kdp.ko
SHA-256 d856daabe2dc8dc1cfb922cbce3ead936659fac353873d1f98b01e7015d009f9

ksud-e3q-S928BXXU6ZZHL-kdp
SHA-256 9143b7d992a6e6ea3c999dc9fcc5234af7968274d9628fdb7c9184240c293d97
```

## Support

Feed updated in `targets-v3.json` (payload `e3q-S928BXXU6ZZHL`, models
`SM-S928B`, kernel `6.1.162`) and mirrored in `targets-v2.json`.

## Hardware validation

The exact S928B ZZHL device reached bootstrap root three times
(`uid=2000->0`, `root umh result wake=1 complete=1 retval=0
socket=1`). The no-patch-text `ksud` then loaded the embedded module
without a reboot: `/proc/modules` reported `kernelsu ... Live` and
KernelSU Manager reported `Working <LKM> [Jailbreak mode]` with 5
superusers and 3 modules granted, the exact ZZHL kernel release, and
SELinux Enforcing (validated on the pre-release 32526 driver build;
the published 32525 build is the same source with only the version
string changed). The root is still per-boot because no boot image was
modified; persistent boot survival remains untested.

Stability note: the pselect race wins roughly 1 attempt in 5 on this
build; lost races can panic (NULL dereference in
`rt_mutex_adjust_prio_chain` via a half-constructed fake waiter) and
reboot. Keep the screen on while running; on reboot, retry.
