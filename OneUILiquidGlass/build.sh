#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "usage: $0 <notify|unified> <path-to-OneUILiquidGlass.apk> [output.apk]" >&2
  exit 2
fi

MODE="$1"
INPUT="$(realpath "$2")"
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="${3:-$ROOT/dist/$( [ "$MODE" = notify ] && echo OneUINotifyGlass-v0.3.apk || echo OneUILiquidGlass-Unified-v1.0.apk )}"
OUT="$(realpath -m "$OUT")"

case "$MODE" in
  notify|unified) ;;
  *) echo "mode must be notify or unified" >&2; exit 2 ;;
esac

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/apk" "$ROOT/.local-signing" "$(dirname "$OUT")"
cd "$TMP/apk"
unzip -q "$INPUT"
python3 "$ROOT/scripts/patch_dex.py" classes.dex classes.dex.patched --mode "$MODE"
mv classes.dex.patched classes.dex

if [ "$MODE" = notify ]; then
  python3 "$ROOT/scripts/patch_branding.py" AndroidManifest.xml resources.arsc
fi

rm -f META-INF/ANDROIDD.SF META-INF/ANDROIDD.RSA META-INF/MANIFEST.MF META-INF/*.DSA META-INF/*.EC
zip -qr "$TMP/unsigned.apk" .

KEYSTORE="$ROOT/.local-signing/build.jks"
P12="$ROOT/.local-signing/build.p12"
if [ ! -f "$KEYSTORE" ]; then
  keytool -genkeypair -keystore "$KEYSTORE" -storepass changeit -keypass changeit \
    -alias oneui-glass -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=One UI Glass Local Build, OU=Local Build, O=Community, C=BR" >/dev/null 2>&1
fi
if [ ! -f "$P12" ]; then
  keytool -importkeystore -srckeystore "$KEYSTORE" -srcstorepass changeit \
    -srcalias oneui-glass -srckeypass changeit -destkeystore "$P12" \
    -deststoretype PKCS12 -deststorepass changeit -destkeypass changeit -noprompt >/dev/null 2>&1
fi

cp "$TMP/unsigned.apk" "$TMP/v1.apk"
jarsigner -keystore "$KEYSTORE" -storepass changeit -keypass changeit \
  -sigalg SHA256withRSA -digestalg SHA-256 "$TMP/v1.apk" oneui-glass >/dev/null 2>&1
python3 "$ROOT/scripts/sign_v2.py" "$TMP/v1.apk" "$OUT" --p12 "$P12" --password changeit
python3 "$ROOT/scripts/verify_v2.py" "$OUT"
jarsigner -verify "$OUT" >/dev/null
sha256sum "$OUT"
