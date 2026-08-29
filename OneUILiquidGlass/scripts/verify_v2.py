#!/usr/bin/env python3
"""Verify the RSA/SHA-256 APK Signature Scheme v2 block emitted by sign_v2.py."""
from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

MAGIC = b"APK Sig Block 42"
V2 = 0x7109871A
ALG = 0x0103
CHUNK = 1024 * 1024


def find_eocd(data: bytes) -> int:
    off = data.rfind(b"PK\x05\x06", max(0, len(data) - 65557))
    if off < 0:
        raise ValueError("EOCD not found")
    return off


def lp_read(data: bytes, off: int) -> tuple[bytes, int]:
    n = struct.unpack_from("<I", data, off)[0]
    start = off + 4
    return data[start:start + n], start + n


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


def verify(data: bytes) -> tuple[int, int, str, str]:
    eocd = find_eocd(data)
    cd = struct.unpack_from("<I", data, eocd + 16)[0]
    if data[cd - 16:cd] != MAGIC:
        raise ValueError("v2 magic missing")

    size2 = struct.unpack_from("<Q", data, cd - 24)[0]
    start = cd - (size2 + 8)
    size1 = struct.unpack_from("<Q", data, start)[0]
    if size1 != size2:
        raise ValueError("APK Signing Block size mismatch")

    p = start + 8
    end = cd - 24
    v2 = None
    while p < end:
        n = struct.unpack_from("<Q", data, p)[0]
        p += 8
        ident = struct.unpack_from("<I", data, p)[0]
        value = data[p + 4:p + n]
        p += n
        if ident == V2:
            v2 = value
    if v2 is None:
        raise ValueError("no v2 signer block")

    signer, _ = lp_read(v2, 0)
    signed_data, off = lp_read(signer, 0)
    signatures, off = lp_read(signer, off)
    public_key_der, off = lp_read(signer, off)

    digests, sd_off = lp_read(signed_data, 0)
    certificates, sd_off = lp_read(signed_data, sd_off)
    _, sd_off = lp_read(signed_data, sd_off)

    digest_record, _ = lp_read(digests, 0)
    alg = struct.unpack_from("<I", digest_record, 0)[0]
    expected_digest, _ = lp_read(digest_record, 4)
    cert_der, _ = lp_read(certificates, 0)

    sig_record, _ = lp_read(signatures, 0)
    sig_alg = struct.unpack_from("<I", sig_record, 0)[0]
    signature, _ = lp_read(sig_record, 4)
    if alg != ALG or sig_alg != ALG:
        raise ValueError("unexpected signature algorithm")

    cert = x509.load_der_x509_certificate(cert_der)
    public_key = cert.public_key()
    public_key.verify(signature, signed_data, padding.PKCS1v15(), hashes.SHA256())
    encoded_key = public_key.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    if encoded_key != public_key_der:
        raise ValueError("public key mismatch")

    central_dir = data[cd:eocd]
    eocd_for_digest = bytearray(data[eocd:])
    struct.pack_into("<I", eocd_for_digest, 16, start)
    calculated = content_digest([data[:start], central_dir, bytes(eocd_for_digest)])
    if calculated != expected_digest:
        raise ValueError("APK content digest mismatch")

    return start, cd, cert.subject.rfc4514_string(), expected_digest.hex()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    args = ap.parse_args()
    print(verify(Path(args.apk).read_bytes()))


if __name__ == "__main__":
    main()
