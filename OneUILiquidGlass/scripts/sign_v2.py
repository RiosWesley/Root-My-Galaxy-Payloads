#!/usr/bin/env python3
"""Minimal APK Signature Scheme v2 signer for RSA/SHA-256 local builds."""
from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12

APK_SIG_BLOCK_MAGIC = b"APK Sig Block 42"
V2_ID = 0x7109871A
ALG_RSA_PKCS1_SHA256 = 0x0103
CHUNK = 1024 * 1024


def lp32(data: bytes) -> bytes:
    return struct.pack("<I", len(data)) + data


def find_eocd(data: bytes) -> int:
    start = max(0, len(data) - (0xFFFF + 22))
    off = data.rfind(b"PK\x05\x06", start)
    if off < 0:
        raise ValueError("ZIP EOCD not found")
    comment_len = struct.unpack_from("<H", data, off + 20)[0]
    if off + 22 + comment_len != len(data):
        raise ValueError("EOCD/comment length mismatch")
    return off


def content_digest(sections: list[bytes]) -> bytes:
    chunk_digests = []
    for section in sections:
        for pos in range(0, len(section), CHUNK):
            chunk = section[pos:pos + CHUNK]
            chunk_digests.append(hashlib.sha256(
                b"\xA5" + struct.pack("<I", len(chunk)) + chunk
            ).digest())
    return hashlib.sha256(
        b"\x5A" + struct.pack("<I", len(chunk_digests)) + b"".join(chunk_digests)
    ).digest()


def build_v2_block(digest: bytes, private_key: rsa.RSAPrivateKey, cert_der: bytes) -> bytes:
    digest_record = lp32(struct.pack("<I", ALG_RSA_PKCS1_SHA256) + lp32(digest))
    digests = lp32(digest_record)
    certificates = lp32(lp32(cert_der))
    attributes = lp32(b"")
    signed_data = digests + certificates + attributes

    signature = private_key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
    signature_record = lp32(struct.pack("<I", ALG_RSA_PKCS1_SHA256) + lp32(signature))
    signatures = lp32(signature_record)
    public_key_der = private_key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    signer = lp32(signed_data) + signatures + lp32(public_key_der)

    # APK Signature Scheme v2 encodes the value as a length-prefixed signer
    # sequence, and each signer inside that sequence is length-prefixed too.
    # The previous implementation omitted the outer sequence prefix, which
    # Android rejected with "No supported signatures found".
    v2_value = lp32(lp32(signer))

    pair_payload = struct.pack("<I", V2_ID) + v2_value
    pair = struct.pack("<Q", len(pair_payload)) + pair_payload
    size = len(pair) + 24
    return struct.pack("<Q", size) + pair + struct.pack("<Q", size) + APK_SIG_BLOCK_MAGIC


def sign(apk: bytes, p12: bytes, password: bytes) -> bytes:
    key, cert, _ = pkcs12.load_key_and_certificates(p12, password)
    if not isinstance(key, rsa.RSAPrivateKey) or cert is None:
        raise ValueError("PKCS#12 must contain an RSA private key and certificate")
    cert_der = cert.public_bytes(serialization.Encoding.DER)

    eocd_off = find_eocd(apk)
    cd_size = struct.unpack_from("<I", apk, eocd_off + 12)[0]
    cd_off = struct.unpack_from("<I", apk, eocd_off + 16)[0]
    if cd_off + cd_size != eocd_off:
        raise ValueError("ZIP64 or non-contiguous central directory is not supported")

    before_cd = apk[:cd_off]
    central_dir = apk[cd_off:eocd_off]
    eocd_for_digest = bytearray(apk[eocd_off:])
    struct.pack_into("<I", eocd_for_digest, 16, cd_off)
    digest = content_digest([before_cd, central_dir, bytes(eocd_for_digest)])
    block = build_v2_block(digest, key, cert_der)

    final_eocd = bytearray(apk[eocd_off:])
    struct.pack_into("<I", final_eocd, 16, cd_off + len(block))
    return before_cd + block + central_dir + bytes(final_eocd)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--p12", required=True)
    ap.add_argument("--password", default="changeit")
    args = ap.parse_args()
    result = sign(Path(args.input).read_bytes(), Path(args.p12).read_bytes(), args.password.encode())
    Path(args.output).write_bytes(result)
    print(f"wrote {args.output} sha256={hashlib.sha256(result).hexdigest()}")


if __name__ == "__main__":
    main()
