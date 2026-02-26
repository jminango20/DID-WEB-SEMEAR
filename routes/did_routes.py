"""
DID Document routes — Cooperative + Beekeeper DIDs.

Serves W3C DID Documents:
    GET /.well-known/did.json          - Cooperative DID
    GET /apicultores/<slug>/did.json   - Beekeeper DID

Both endpoints are public and require no authentication.
"""

import json
import os
from flask import Blueprint, jsonify

from config import config
from utils.did import create_did_document, save_did_document

did_bp = Blueprint('did', __name__)


@did_bp.route('/.well-known/did.json', methods=['GET'])
def get_did_document():
    """
    Serve the Cooperative DID Document at the well-known URL.

    Serves the pre-generated file if it exists, otherwise generates it on the fly.
    Regenerates if the domain changed or the key on disk doesn't match the current key.

    Returns:
        JSON response with Content-Type application/did+json.
    """

    did_json_path = os.path.join('static', '.well-known', 'did.json')

    did_document = None

    if os.path.exists(did_json_path):
        with open(did_json_path, 'r', encoding='utf-8') as f:
            did_document = json.load(f)
        # Regenerate if domain changed OR if the public key on disk no longer matches
        if did_document.get('id') != f"did:web:{config.DID_WEB_DOMAIN}":
            did_document = None
        else:
            try:
                fresh = create_did_document(config.DID_WEB_DOMAIN, config.PUBLIC_KEY_PATH)
                cached_key = did_document.get('verificationMethod', [{}])[0].get('publicKeyMultibase')
                fresh_key = fresh.get('verificationMethod', [{}])[0].get('publicKeyMultibase')
                if cached_key != fresh_key:
                    did_document = None  # Key changed — force regeneration
            except Exception:
                did_document = None

    if not did_document:
        try:
            did_document = create_did_document(
                domain=config.DID_WEB_DOMAIN,
                public_key_path=config.PUBLIC_KEY_PATH
            )
            save_did_document(did_document)
        except FileNotFoundError:
            return jsonify({
                "error": "Documento DID não disponível",
                "details": "Chave pública não encontrada. Execute: python generate_keys.py"
            }), 503

    response = jsonify(did_document)
    response.headers['Content-Type'] = 'application/did+json'
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response


@did_bp.route('/apicultores/<slug>/did.json', methods=['GET'])
def beekeeper_did_document(slug: str):
    """
    Serve a beekeeper's DID Document.

    W3C DID:Web resolution:
        did:web:coopamel.replit.app:apicultores:joao-silva
        - GET /apicultores/joao-silva/did.json

    The file is pre-generated when the beekeeper registers
    (see utils/did_multipath.py - save_beekeeper_did_document).

    Args:
        slug: Beekeeper's URL-safe slug, e.g. "joao-silva"

    Returns:
        JSON response with Content-Type application/did+json.
        404 if the beekeeper DID does not exist.

    Study:
        get_did_document() above — same pattern, different file path.

    TODO: implement this endpoint
    """
    did_json_path = os.path.join('static', 'apicultores', slug, 'did.json')
    if not os.path.exists(did_json_path):
        return jsonify({"error": "DID do apicultor não encontrado", "slug": slug}), 404
    with open(did_json_path, 'r', encoding='utf-8') as f:
        did_document = json.load(f)
    response = jsonify(did_document)
    response.headers['Content-Type'] = 'application/did+json'
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response
