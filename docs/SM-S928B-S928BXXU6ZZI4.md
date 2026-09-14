# SM-S928B / S928BXXU6ZZI4 porting record

Port of the Galaxy S24 Ultra International firmware support to the
Root-My-Galaxy-Payloads project, derived from `e3q-S928BXXU6ZZHL` (see
`SM-S928B-S928BXXU6ZZHL.md`) using the ZZHL→ZZI4 OTA delta
(`S24 Ultra ZZHL-ZZI4.zip`, 600 MB, `QB36236088`).

## Evidence

| Field | Value |
| --- | --- |
| Package model | `SM-S928B` (e3q) |
| AP/PDA package | `S928BXXU6ZZI4` |
| Android build ID | `CP2A.260605.016` |
| SDK / security patch | `37` / `2026-08-05` |
| Build fingerprint | `samsung/e3qxxx/e3q:17/CP2A.260605.016/S928BXXU6ZZI4:user/release-keys` |
| Kernel release | `6.1.162-android14-11-34343818-abS928BXXU6ZZI4` |
| Kernel toolchain | same clang 17.0.2 build as ZZHL |

## Kernel chain

| Object | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| ZZHL source `boot.img` (verified) | 100,663,296 | `8efd0e667e187510ce5b3f7f3d289953e02375492cfb0c470d097e959d683d1e` |
| OTA `boot.img.p` (BSDIFF40) | 263,918 | from `S24 Ultra ZZHL-ZZI4.zip` |
| Reconstructed ZZI4 `boot.img` | 100,663,296 | `abc5a0297fd47e9cdfb4d0b84ecb907e1de0dc45303ab8d5c28107b0f6bd5cd5` (SHA-1 `53caf4d2b75e3ff000167d30d091905eae1e72a3`, Samsung-exact) |
| ZZI4 raw kernel payload | 38,140,416 | `1cb3c049d7e6ecef8e1cffbdeb0203db0b40e58cd3a98f372bb519cbcbdfa5b0` |
| Recovered `vmlinux.elf` | — | base `0xffffffc008000000` |
| Extracted `vmlinux.btf` | 5,991,976 | `00f86d507632aa76102e8b7bf783fb778373529e2c5d88f9fa2e53aa7442bea0` (byte-identical to ZZHL) |

Same kernel size as ZZHL; ~20% of bytes differ (rebuilt image), but the
symbol movement is minimal and fully audited (below), and the BTF is
identical, so no layout changed.

## Symbol audit vs ZZHL

103,784 unique symbols recovered. Unchanged: `call_usermodehelper_exec_work`,
`system_unbound_wq`, `noop_llseek`, `generic_file_splice_read`,
`configfs_*`, `anon_pipe_buf_ops`, `ashmem_fops`, `ashmem_miscs`,
`init_task`, `root_task_group`, `sysctl_bootid`, `worker_thread`
(`0xdb2fc`, same `bl schedule` at `0xdb398` → caller `0xdb39c`),
`nfulnl_logger`, `loggers`, `selinux_state`, `random_table`,
`sys_call_table`, trace event (`106`).

Changed: all six `ashmem_*` functions (`-0x8c`, e.g. `ashmem_ioctl`
`0x00d44e8c`), `kmalloc_caches` (`-0x60`, `0x01781458`), and the
`"nfnetlink_log"` string (`-0x1a`, single occurrence `0x016ba421`,
verified against `nfulnl_logger.name`). The `boot_id` `.data` slot
(`0x02396a98`), `ASHMEM_MISC_FOPS` (`0x023dc200`, fops members
re-verified against the new ashmem addresses), and enforcing (`+0x0`)
are unchanged.

## Profile

`src/targets/e3q-S928BXXU6ZZI4/` contains the target header (12 lines
differ from ZZHL: labels, fingerprint, the six ashmem offsets,
`KMALLOC_CACHES_OFF`, `SLIDE_NFULNL_LOGGER_OFF`, fingerprint path)
and the regenerated P0 table (direct convention, generator proven
byte-identical on DZF2; 32 rows / 256 qwords read back).

## Payload build

Built with Android NDK r28 (`aarch64-linux-android35`, `-Oz`,
`APP_S928_STABLE_RACE=1`), padded to 104,128 bytes:

```text
artifacts/e3q-S928BXXU6ZZI4/cve-2026-43499-app.so
size 104128
SHA-256 4f4255f51618e0a4044f383234f72822128e1efbca78e41149416afb52b73566
```

Note: built from the current tree, which carries the experimental
per-attempt fops-delay diversity tweak in `slide_app.c` (uncommitted
at port time); ZZHL validation of that tweak is pending.

## KernelSU late-load module

KernelSU clean `v3.2.5` plus the repository Samsung
KDP/RKP/DEFEX patch, built in the DDK container
`ghcr.io/ylarod/ddk-min:android14-6.1-20260313` with the exact target
release and `CONFIG_KSU_SAMSUNG_NO_PATCH_TEXT=y`:

```text
vermagic: 6.1.162-android14-11-34343818-abS928BXXU6ZZI4 SMP preempt mod_unload modversions aarch64
```

`check_symbol` passes against the recovered ZZI4 `vmlinux.elf`. The
manual-relocation audit reports 202 undefined imports, 0 missing from
the target symbol table, an empty `__versions` section, and 0 CRC
mismatches. The module was stripped (`398,432` bytes), embedded in
`ksud`, and `ksud` rebuilt with NDK 28.2 (driver version 32525).

| File | Size (bytes) | Purpose |
| --- | ---: | --- |
| `kernelsu/android14-6.1_kernelsu-e3q-S928BXXU6ZZI4-kdp.ko` | 398,432 | exact-release no-patch-text module |
| `kernelsu/ksud-e3q-S928BXXU6ZZI4-kdp` | 4,748,456 | late-load binary embedding the module |

```text
android14-6.1_kernelsu-e3q-S928BXXU6ZZI4-kdp.ko
SHA-256 065e4819971aae338df713393ae4fb7d9f169167ca9d019b3dc00b218e3aeca4

ksud-e3q-S928BXXU6ZZI4-kdp
SHA-256 a6db5b9d28725d47975efc39c75d94fc2f66b7d12687a1aeaf53cefc0ec8373e
```

## Support

Feed updated in `targets-v3.json` (payload `e3q-S928BXXU6ZZI4`, models
`SM-S928B`, kernel `6.1.162`) and mirrored in `targets-v2.json`.

## Hardware validation

Pending: the device was still on ZZHL when this port was derived.
Validate bootstrap root plus `ksud` late-load on the exact ZZI4
firmware before publishing the app bundle. The exploit race on the
sibling ZZHL build wins roughly 1 attempt in 5 with occasional
rebooting losses; run with the screen on and retry after reboot.
