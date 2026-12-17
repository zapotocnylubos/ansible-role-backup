"""Derives the SSH keys of the backup role from the fleet's secret, so the store knows every client's key from
inventory alone. The private key is written in OpenSSH's format without randomness, so applying twice changes
nothing."""

import base64
import hashlib
import struct

from ansible.errors import AnsibleFilterError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _string(data):
    return struct.pack(">I", len(data)) + data


def _keypair(private_key):
    raw_private = private_key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    raw_public = private_key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    public_blob = _string(b"ssh-ed25519") + _string(raw_public)
    check = hashlib.sha256(raw_private).digest()[:4]
    private_section = check + check + public_blob + _string(raw_private + raw_public) + _string(b"backup")
    private_section += bytes(range(1, 8 - len(private_section) % 8 + 1)) if len(private_section) % 8 else b""
    body = (
        b"openssh-key-v1\0"
        + _string(b"none")
        + _string(b"none")
        + _string(b"")
        + struct.pack(">I", 1)
        + _string(public_blob)
        + _string(private_section)
    )
    encoded = base64.b64encode(body).decode()
    lines = [encoded[i:i + 70] for i in range(0, len(encoded), 70)]
    return {
        "private": "-----BEGIN OPENSSH PRIVATE KEY-----\n" + "\n".join(lines) + "\n-----END OPENSSH PRIVATE KEY-----\n",
        "public": "ssh-ed25519 " + base64.b64encode(public_blob).decode(),
    }


def backup_derived_key(secret, purpose):
    """An ed25519 key pair from the secret and a purpose, such as "client:<label>" or "verifier"."""
    if not secret:
        raise AnsibleFilterError("backup_derived_key needs a secret")
    seed = hashlib.sha256(("backup:" + purpose + ":" + secret).encode()).digest()
    return _keypair(Ed25519PrivateKey.from_private_bytes(seed))


def backup_key_from_private(private_text):
    """The key pair of a given OpenSSH ed25519 private key, rewritten in the same deterministic form."""
    try:
        key = serialization.load_ssh_private_key(private_text.encode(), password=None)
    except ValueError as error:
        raise AnsibleFilterError("backup_client_key is not an unencrypted OpenSSH private key: %s" % error) from error
    if not isinstance(key, Ed25519PrivateKey):
        raise AnsibleFilterError("backup_client_key must be an ed25519 key")
    return _keypair(key)


class FilterModule:
    def filters(self):
        return {"backup_derived_key": backup_derived_key, "backup_key_from_private": backup_key_from_private}
