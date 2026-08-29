# One UI Liquid Glass - notification patch + unified build

Patch tooling for an LSPosed module that applies the existing One UI Liquid Glass renderer to Samsung SystemUI notifications, including grouped notifications.

## Builds

### Notification-only v0.3

Keeps the separate notification-module behavior that was tested successfully:

- hooks `ExpandableNotificationRow` / notification backgrounds;
- hooks notification text adaptation;
- keeps shade visibility tracking;
- disables Quick Settings hooks in this flavor;
- fixes grouped notification cards by no longer suppressing the child surfaces Samsung uses to compose collapsed groups;
- uses package `dev.codex.oneuinotifyglass`, so it can coexist with the upstream QS module.

### Unified v1.0

One APK for both surfaces:

- preserves the complete upstream Quick Settings install path;
- adds `hookNotifications()` and `hookNotificationText()` after the upstream installer;
- includes the same grouped-notification fix from v0.3;
- keeps the original package `dev.codex.oneuiliquidglass`.

Because the unified build is signed with a different key from upstream, Android will normally require uninstalling the upstream APK before installing it. LSPosed scope should remain limited to **System UI / `com.android.systemui`**.

## Why binary patching instead of dumping the decompiled app

The notification renderer is already present in the supplied APK. The useful change is small. This repository therefore stores a reproducible patcher instead of copying an entire third-party decompilation into Git history. `scripts/patch_dex.py` parses the DEX tables, locates the relevant methods by class/name, validates their expected shape, applies the patch, and recalculates the DEX SHA-1 signature and Adler32 checksum.

For the notification flavor, the patched `classes.dex` produced by this source is byte-for-byte identical to the tested v0.3 DEX.

## Build

Requirements: Python 3, Java (`keytool` + `jarsigner`), `zip`, `unzip`, and Python `cryptography` for APK Signature Scheme v2.

```bash
./build.sh notify /path/to/OneUILiquidGlass.apk
./build.sh unified /path/to/OneUILiquidGlass.apk
```

Local signing keys are generated under `.local-signing/` and are ignored by Git. Do not commit them. The script applies both JAR/v1 signing and APK Signature Scheme v2, then verifies both.

## Relevant files

- `scripts/patch_dex.py` - DEX parser and notification/unified patches
- `scripts/patch_branding.py` - separate package/label for notification-only flavor
- `scripts/sign_v2.py` - minimal RSA/SHA-256 APK Signature Scheme v2 signer
- `scripts/verify_v2.py` - verifies the v2 block, RSA signature and content digest
- `docs/patches.md` - method-level explanation
- `NOTICE.md` - upstream/redistribution notice

## Safety

SystemUI hooks can soft-crash or boot-loop the UI when Samsung changes internal classes. Keep a recovery path available and disable the module from LSPosed/recovery if SystemUI becomes unstable.
