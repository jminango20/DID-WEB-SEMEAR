"""
Honey Origin Quality Certificate — W3C Verifiable Credential creation.

Creates credentials of type HoneyOriginQualityCertificate following W3C VC Data Model 1.1
with Ed25519Signature2020 proofs. The cooperative signs all honey credentials.
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone

from utils.crypto import sign_credential, load_private_key
from config import config


def generate_claim_id() -> str:
    return str(uuid.uuid4()).replace('-', '')[:16].upper()


def generate_blockchain_hash(honey_batch: dict, quality_analysis: dict, certifications: dict) -> str:
    """
    Simulate blockchain anchoring with SHA-256 over all honey content.

    In a real system this would be a transaction hash on Ethereum/Polygon.
    For this PoC, we compute a deterministic SHA-256 hash from the full honey data
    and store it. The verifier shows it labeled as "Simulado".

    The hash covers honeyBatch + qualityAnalysis + certifications so that any
    tampering with ANY field invalidates the hash.

    Args:
        honey_batch: dict with batchNumber, harvestDate, location, coordinates,
                     floralType, quantityKg
        quality_analysis: dict with moisture, hmf, qualityScore
        certifications: dict with organic (certified, standard) and sustainable

    Returns:
        64-character lowercase hex string (SHA-256 digest)
    """
    payload = {
        "honeyBatch": honey_batch,
        "qualityAnalysis": quality_analysis,
        "certifications": certifications,
    }
    # sort_keys=True ensures deterministic serialization regardless of insertion order
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def create_honey_credential(
    claim_id: str,
    beekeeper_did: str,
    beekeeper_name: str,
    beekeeper_email: str,
    batch_number: str,
    harvest_date: str,
    location: str,
    latitude: float,
    longitude: float,
    floral_type: str,
    quantity_kg: float,
    moisture: float,
    hmf: float,
    quality_score: int,
    organic_certified: bool,
    organic_standard: str,
    sustainable: bool,
    evidence: dict = None
) -> tuple:
    """
    Create and sign a W3C VerifiableCredential of type HoneyOriginQualityCertificate.

    The credential structure is:
    {
        "@context": [...],
        "id": "{cooperative_did}/credentials/{claim_id}",
        "type": ["VerifiableCredential", "HoneyOriginQualityCertificate"],
        "issuer": "{cooperative_did}",
        "issuanceDate": "{now_iso}",
        "credentialSubject": {
            "id": "{beekeeper_did}",
            "name": "{beekeeper_name}",
            "email": "{beekeeper_email}",
            "blockchainHash": "{blockchain_hash}",   <- covers all honey data
            "honeyBatch": {
                "batchNumber": "{batch_number}",
                "harvestDate": "{harvest_date}",
                "location": "{location}",
                "coordinates": {"latitude": {lat}, "longitude": {lon}},
                "floralType": "{floral_type}",
                "quantityKg": {quantity_kg}
            },
            "qualityAnalysis": {
                "moisture": {moisture},        
                "hmf": {hmf},                  
                "qualityScore": {quality_score}
            },
            "certifications": {
                "organic": {
                    "certified": {organic_certified},
                    "standard": "{organic_standard}"
                },
                "sustainable": {sustainable}
            }
        },
        "proof": {
            "type": "Ed25519Signature2020",
            "created": "{now_iso}",
            "verificationMethod": "{cooperative_did}#key-1",
            "proofPurpose": "assertionMethod",
            "jws": "{jws_string}"
        }
    }

    Args:
        claim_id: Pre-generated claim ID (for file naming consistency)
        evidence: Optional dict with processPhotos (list of URLs) and labDocument (URL)

    Returns:
        Tuple of (signed_credential_dict, blockchain_hash)
    """
    now = datetime.now(timezone.utc).isoformat()

    cooperative_did = config.DID_METHOD

    honey_batch = {
        "batchNumber": batch_number,
        "harvestDate": harvest_date,
        "location": location,
        "coordinates": {
            "latitude": latitude,
            "longitude": longitude
        },
        "floralType": floral_type,
        "quantityKg": quantity_kg
    }
    quality_analysis = {
        "moisture": moisture,
        "hmf": hmf,
        "qualityScore": quality_score
    }
    certifications = {
        "organic": {
            "certified": organic_certified,
            "standard": organic_standard
        },
        "sustainable": sustainable
    }

    blockchain_hash = generate_blockchain_hash(honey_batch, quality_analysis, certifications)

    credential_subject = {
        "id": beekeeper_did,
        "name": beekeeper_name,
        "email": beekeeper_email,
        "blockchainHash": blockchain_hash,
        "honeyBatch": honey_batch,
        "qualityAnalysis": quality_analysis,
        "certifications": certifications
    }

    # Add evidence if provided
    if evidence:
        credential_subject["evidence"] = evidence

    credential = {
        "@context": [
            "https://www.w3.org/2018/credentials/v1",
            "https://w3id.org/security/suites/ed25519-2020/v1"
        ],
        "id": f"{cooperative_did}/credentials/{claim_id}",
        "type": ["VerifiableCredential", "HoneyOriginQualityCertificate"],
        "issuer": cooperative_did,
        "issuanceDate": now,
        "credentialSubject": credential_subject
    }

    private_key = load_private_key(config.COOPERATIVE_PRIVATE_KEY)
    jws = sign_credential(credential, private_key)

    credential["proof"] = {
        "type": "Ed25519Signature2020",
        "created": now,
        "verificationMethod": f"{cooperative_did}#key-1",
        "proofPurpose": "assertionMethod",
        "jws": jws
    }

    return (credential, blockchain_hash)
