# e3q-S928BXXU6ZZI4 target profile

Galaxy S24 Ultra International (`SM-S928B`) build `S928BXXU6ZZI4`
(Android 17, One UI 9), kernel
`6.1.162-android14-11-34343818-abS928BXXU6ZZI4`.

Ported from the `e3q-S928BXXU6ZZHL` profile using the ZZHL→ZZI4 OTA
delta. The ZZI4 boot image was reconstructed byte-exact from the
verified ZZHL boot plus the OTA `boot.img.p` bsdiff (both Samsung
hashes verified). Same kernel base/build as ZZHL
(`6.1.162-android14-11-34343818`); only ashmem moved (`-0x8c`),
`kmalloc_caches` moved (`-0x60`), and the `"nfnetlink_log"` string
moved (`-0x1a`). The BTF blob is byte-identical to ZZHL, so every
structure layout is unchanged.

Build fingerprint:
`samsung/e3qxxx/e3q:17/CP2A.260605.016/S928BXXU6ZZI4:user/release-keys`.

Hardware validation: pending (device still on ZZHL at port time).
No boot image was modified; root remains per-boot by design.

Detail: `docs/SM-S928B-S928BXXU6ZZI4.md`. Use only on this exact firmware.
