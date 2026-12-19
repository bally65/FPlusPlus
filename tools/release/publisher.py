"""Prepare or check a separate offline publisher authorization for a verified preview.

The private key stays with the operator of the external signing service.
"""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from attest import identity, ssl, unpack
from bundle import validate
from inventory import checksum, encode


def checked_pin(value):
    if not re.fullmatch(r'[a-fA-F0-9]{64}', value):
        raise ValueError("expected a public key SHA-256 fingerprint")
    return value.lower()


def statement(evidence, preview_pin):
    """Bind a domain, the complete evidence ZIP and the exact release label."""
    receipt = json.loads(unpack(evidence)["snapshot.json"])
    pin = checked_pin(preview_pin)
    if receipt["public_key_sha256"] != pin:
        raise ValueError("wrong preview identity")
    sources = [s for s in receipt["subjects"] if s["role"] == "source"]
    if len(sources) != 1:
        raise ValueError("expected one source")
    return encode(dict(format="fpp-publisher-authorization-v1",
                       purpose="authorize release of the exact F++ preview artifacts",
                       evidence_sha256=checksum(evidence.read_bytes()),
                       preview_public_key_sha256=pin, source=sources[0]))


def check_signature(evidence, public, signature, publisher_pin):
    """Check authorization, then return the authenticated temporary preview pin."""
    expected = checked_pin(publisher_pin)
    if public.stat().st_size > 4096 or signature.stat().st_size != 64:
        raise ValueError("invalid publisher input length")
    pem = public.read_bytes()
    if not re.fullmatch(rb"-----BEGIN PUBLIC KEY-----\r?\n[A-Za-z0-9+/=\r\n]+-----END PUBLIC KEY-----\s*", pem):
        raise ValueError("expected a single public PEM")
    with TemporaryDirectory(prefix="fpp publisher verification ") as tmp:
        key = Path(tmp) / "publisher.pem"
        key.write_bytes(pem)
        if identity(key) != expected:
            raise ValueError("unexpected publisher fingerprint")
        if not ssl("pkey", "-in", key, "-pubin", "-noout", "-text_pub").startswith(b"ED25519 Public-Key:"):
            raise ValueError("an Ed25519 publisher public key is required")
        receipt = json.loads(unpack(evidence)["snapshot.json"])
        preview_pin = checked_pin(receipt["public_key_sha256"])
        if expected == preview_pin:
            raise ValueError("the preview key cannot authorize itself")
        path = Path(tmp) / "release.json"
        path.write_bytes(statement(evidence, preview_pin))
        ssl("pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", key,
            "-sigfile", signature, "-in", path)
    return preview_pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    prepare = actions.add_parser("prepare", help="write an unsigned request after preview verification")
    prepare.add_argument("request", type=Path)
    prepare.add_argument("--preview-fingerprint", required=True)
    verify = actions.add_parser("verify", help="verify publisher authorization, then the preview set")
    verify.add_argument("--public", required=True, type=Path)
    verify.add_argument("--signature", required=True, type=Path)
    verify.add_argument("--publisher-fingerprint", required=True)
    for action in (prepare, verify):
        action.add_argument("evidence", type=Path)
        action.add_argument("--schema", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        validate(args.evidence, args.preview_fingerprint, args.schema)
        data = statement(args.evidence, args.preview_fingerprint)
        with args.request.open("xb") as out:
            out.write(data)
        print("Prepared an unsigned request. No publisher approval is asserted.")
        return
    pin = check_signature(args.evidence, args.public, args.signature, args.publisher_fingerprint)
    validate(args.evidence, pin, args.schema)
    print("PASS publisher signature for the supplied public key and the complete preview set")


if __name__ == "__main__":
    main()
