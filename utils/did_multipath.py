"""
Multi-path DID support — Beekeeper DID generation.

This module handles:
  1. Slug generation from beekeeper names (with conflict resolution)
  2. Ed25519 keypair generation per beekeeper
  3. W3C DID Document creation for beekeeper DIDs
  4. Saving DID documents to static/apicultores/{slug}/did.json

Key concept — DID:Web path resolution:
    did:web:coopamel.app:apicultores:joao-silva
    → https://coopamel.app/apicultores/joao-silva/did.json

Key concept — controller vs id:
    - Beekeeper DID document has:
        "id": "did:web:coopamel.app:apicultores:joao-silva"
        "controller": "did:web:coopamel.app"  ← cooperative controls the beekeeper key
    - This means the cooperative holds the beekeeper private keys (managed custody)
"""

import os
import re
import json
import base64
import unicodedata

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

from config import config


def generate_slug(name: str, existing_slugs: list = None) -> str:
    """
    Convert a full name to a URL-safe slug.

    Examples:
        "João Silva"   → "joao-silva"
        "María Santos" → "maria-santos"
        "João Silva" (when "joao-silva" exists) → "joao-silva-2"

    Args:
        name: Full name, e.g. "João Silva"
        existing_slugs: List of slugs already in use (for conflict avoidance).
                        Pass [] or None if not checking conflicts.

    Returns:
        URL-safe lowercase slug string.
    """
    # Decompose accented characters: "ã" → "a" + combining tilde
    normalized = unicodedata.normalize('NFD', name)
    
    # Drop combining marks (the accents/diacritics themselves)
    ascii_name = ''.join(c for c in normalized if unicodedata.category(c) != 'Mn')
    
    # Lowercase and strip leading/trailing whitespace
    slug = ascii_name.lower().strip()
    
    # Remove characters that are not letters, digits, spaces, or hyphens
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    
    # Collapse multiple spaces/hyphens into a single hyphen
    slug = re.sub(r'[\s-]+', '-', slug)
    slug = slug.strip('-')

    # Resolve conflicts: if slug taken, try slug-2, slug-3, ...
    if existing_slugs:
        if slug in existing_slugs:
            counter = 2
            while f'{slug}-{counter}' in existing_slugs:
                counter += 1
            slug = f'{slug}-{counter}'

    return slug


def create_beekeeper_keypair(slug: str) -> tuple:
    """
    Generate Ed25519 keypair for a beekeeper and store in keys/apicultores/{slug}/.

    Directory structure created:
        keys/apicultores/{slug}/private_key.pem   (KEEP SECRET)
        keys/apicultores/{slug}/public_key.pem

    Returns:
        (private_key_object, public_key_object)
    """
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    key_dir = os.path.join('keys', 'apicultores', slug)
    os.makedirs(key_dir, exist_ok=True)

    with open(os.path.join(key_dir, 'private_key.pem'), 'wb') as f:
        f.write(private_pem)
    with open(os.path.join(key_dir, 'public_key.pem'), 'wb') as f:
        f.write(public_pem)

    return (private_key, public_key)


def create_beekeeper_did_document(slug: str, public_key) -> dict:
    """
    Create W3C DID Document for a beekeeper.

    The DID is:
        did:web:coopamel.app:apicultores:{slug}

    IMPORTANT: controller = cooperative DID (not the beekeeper's own DID).
    This means the cooperative controls the key — managed custody model.

    Example output:
        {
            "@context": [...],
            "id": "did:web:coopamel.app:apicultores:joao-silva",
            "controller": "did:web:coopamel.app",
            "verificationMethod": [{
                "id": "did:web:...#key-1",
                "type": "Ed25519VerificationKey2020",
                "controller": "did:web:coopamel.app",
                "publicKeyMultibase": "<base64-encoded-public-key>"
            }],
            "authentication": ["did:web:...#key-1"],
            "assertionMethod": ["did:web:...#key-1"]
        }

    Args:
        slug: Beekeeper's slug, e.g. "joao-silva"
        public_key: Ed25519PublicKey object (from create_beekeeper_keypair)

    Returns:
        DID Document dict ready to be saved as JSON.
    """
    cooperative_did = config.DID_METHOD
    beekeeper_did = f"did:web:{config.DID_WEB_DOMAIN}:apicultores:{slug}"

    public_key_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )
    public_key_multibase = base64.b64encode(public_key_bytes).decode('utf-8')

    return {
        "@context": [
            "https://www.w3.org/ns/did/v1",
            "https://w3id.org/security/suites/ed25519-2020/v1"
        ],
        "id": beekeeper_did,
        "controller": cooperative_did,
        "verificationMethod": [
            {
                "id": f"{beekeeper_did}#key-1",
                "type": "Ed25519VerificationKey2020",
                "controller": cooperative_did,
                "publicKeyMultibase": public_key_multibase
            }
        ],
        "authentication": [f"{beekeeper_did}#key-1"],
        "assertionMethod": [f"{beekeeper_did}#key-1"]
    }


def save_beekeeper_did_document(slug: str, did_document: dict) -> str:
    """
    Save DID document to static/apicultores/{slug}/did.json.

    This makes the document accessible at:
        GET /apicultores/{slug}/did.json
    Which resolves the DID:
        did:web:coopamel.app:apicultores:{slug}

    Args:
        slug: Beekeeper's slug
        did_document: The DID Document dict to save

    Returns:
        File path where the document was saved.
    """
    output_dir = os.path.join('static', 'apicultores', slug)
    output_path = os.path.join(output_dir, 'did.json')
    os.makedirs(output_dir, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(did_document, f, indent=2)
    return output_path


def register_beekeeper_did(name: str, existing_slugs: list = None) -> dict:
    """
    Main entry point: generate all DID artifacts for a new beekeeper.

    Orchestrates:
        1. generate_slug(name, existing_slugs) → slug
        2. create_beekeeper_keypair(slug) → (private_key, public_key)
        3. create_beekeeper_did_document(slug, public_key) → did_document
        4. save_beekeeper_did_document(slug, did_document) → file_path

    Args:
        name: Full name of the beekeeper, e.g. "João Silva"
        existing_slugs: List of slugs already in DB to avoid conflicts

    Returns:
        dict with keys:
            - did: str — the beekeeper's DID
            - slug: str — URL-safe slug
            - public_key_multibase: str — base64 public key (for DB storage)
            - did_document: dict — the full DID document
    """
    slug = generate_slug(name, existing_slugs or [])
    _, public_key = create_beekeeper_keypair(slug)
    did_document = create_beekeeper_did_document(slug, public_key)
    save_beekeeper_did_document(slug, did_document)

    return {
        'did': did_document['id'],
        'slug': slug,
        'public_key_multibase': did_document['verificationMethod'][0]['publicKeyMultibase'],
        'did_document': did_document,
    }
