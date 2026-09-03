# e3q-S928BXXU6ZZHL target profile

Galaxy S24 Ultra International (`SM-S928B`) build `S928BXXU6ZZHL`
(Android 17, One UI 9), kernel
`6.1.162-android14-11-34343818-abS928BXXU6ZZHL`.

Ported from zero from the `e3q-S928BXXS6DZF2` profile. The ZZHL boot
image was reconstructed byte-exact from the full DZH2 AP plus the
DZH2→ZZHL OTA `boot.img.p` bsdiff (both Samsung hashes verified),
then all symbols were re-derived from the recovered `vmlinux.elf` and
every structure layout re-verified with `pahole` against the target
BTF (all layouts identical to DZF2).

Build fingerprint:
`samsung/e3qxxx/e3q:17/CP2A.260605.016/S928BXXU6ZZHL:user/release-keys`.

Hardware validation: bootstrap root (`uid=2000->0`, UMH `retval=0`)
plus KernelSU late-load with the exact-release no-patch-text module.
The exploit race is flaky on this build (roughly 1 win in 5 attempts;
lost races can panic and reboot, same class as the DZF2 development
watchdogs). Run with the screen on; if the device reboots, retry.

Detail: `docs/SM-S928B-S928BXXU6ZZHL.md`. Use only on this exact firmware.
