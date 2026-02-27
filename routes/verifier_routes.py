"""
Verifier routes — public interface for third-party honey credential verification.
"""

import json
import os

from flask import Blueprint, render_template, request, jsonify

from config import config
from utils.crypto import verify_credential_signature
from utils.did import fetch_did_document, create_did_document

verifier_bp = Blueprint('verifier', __name__, url_prefix='/verify')


@verifier_bp.route('/', methods=['GET'])
def index():
    """Verifier landing page."""
    return render_template('verifier/index.html')


@verifier_bp.route('/check', methods=['POST'])
def check_credential():
    """
    Verify a credential's signature.

    Accepts JSON body: { "credential": { ...W3C VC... } }
    Returns verification result with honey credential details.

    For honey credentials:
        - issuer = cooperative DID
        - credentialSubject.honeyBatch, .qualityAnalysis, .certifications
    """
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'error': 'JSON é necessário no corpo da solicitação'}), 400

        credential = data.get('credential')
        if not credential:
            return jsonify({'error': 'Nenhuma credencial foi fornecida'}), 400

        issuer_did = credential.get('issuer')
        if not issuer_did:
            return jsonify({'error': 'Credencial inválida: emissor ausente'}), 400

        # Fetch DID document to get the public key.
        # If the issuer is the cooperative, load from local file to avoid external HTTP call.
        try:
            if issuer_did == config.DID_METHOD:
                did_doc = create_did_document(config.DID_WEB_DOMAIN, config.PUBLIC_KEY_PATH)
            else:
                did_doc = fetch_did_document(issuer_did)
        except Exception as e:
            return jsonify({
                'valid': False,
                'error': f'Não foi possível resolver o DID do emissor: {str(e)}',
                'message': 'Não foi possível obter a chave pública do emissor'
            }), 200

        verification_methods = did_doc.get('verificationMethod', [])
        if not verification_methods:
            return jsonify({
                'valid': False,
                'error': 'O documento DID não contém métodos de verificação',
                'message': 'Documento DID inválido'
            }), 200

        public_key_multibase = verification_methods[0].get('publicKeyMultibase')
        if not public_key_multibase:
            return jsonify({
                'valid': False,
                'error': 'Chave pública não encontrada no documento DID',
                'message': 'Chave pública não encontrada'
            }), 200

        # Verify the signature
        try:
            is_valid = verify_credential_signature(credential, public_key_multibase)
        except Exception as e:
            return jsonify({
                'valid': False,
                'error': f'Erro ao verificar a assinatura: {str(e)}',
                'message': 'Erro de verificação'
            }), 200

        # Extract honey-specific fields from credentialSubject
        subject = credential.get('credentialSubject', {})
        honey_batch = subject.get('honeyBatch', {})
        quality = subject.get('qualityAnalysis', {})
        certs = subject.get('certifications', {})

        # Build credentialSubject with all fields including evidence
        credential_subject = {
            'id': subject.get('id'),
            'name': subject.get('name'),
            'email': subject.get('email'),
            'blockchainHash': subject.get('blockchainHash'),
            'honeyBatch': {
                'batchNumber': honey_batch.get('batchNumber'),
                'harvestDate': honey_batch.get('harvestDate'),
                'location': honey_batch.get('location'),
                'coordinates': honey_batch.get('coordinates'),
                'floralType': honey_batch.get('floralType'),
                'quantityKg': honey_batch.get('quantityKg'),
            },
            'qualityAnalysis': {
                'moisture': quality.get('moisture'),
                'hmf': quality.get('hmf'),
                'qualityScore': quality.get('qualityScore'),
            },
            'certifications': certs,
        }

        # Include evidence if present
        if subject.get('evidence'):
            credential_subject['evidence'] = subject.get('evidence')

        result = {
            'valid': is_valid,
            'message': 'Assinatura válida' if is_valid else 'Assinatura inválida',
            'credential': {
                'id': credential.get('id'),
                'type': credential.get('type', []),
                'issuer': issuer_did,
                'issuanceDate': credential.get('issuanceDate'),
                'credentialSubject': credential_subject
            }
        }

        return jsonify(result)

    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
