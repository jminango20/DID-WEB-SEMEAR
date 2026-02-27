"""
Public API endpoints — honey credentials.

All responses are JSON. No authentication required unless noted.

Endpoints:
    GET  /api/credentials/<claim_id>         - Get honey credential by claim ID
    GET  /api/credentials/<claim_id>/qr-verify - QR code for verification
    POST /api/credentials/<claim_id>/claim   - Mark as claimed
    POST /api/credentials/verify             - Verify credential signature
    POST /api/recover                        - Recover credentials by beekeeper email
"""

from functools import wraps
from flask import Blueprint, request, jsonify, session, url_for

from config import config

api_bp = Blueprint('api', __name__, url_prefix='/api')


# ─── Custom Exceptions ────────────────────────────────────────────────────────

class ClaimNotFoundError(Exception):
    pass


class AlreadyClaimedError(Exception):
    pass


# ─── Error Handler Decorator ──────────────────────────────────────────────────

def handle_errors(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except ClaimNotFoundError:
            return jsonify({"error": "Credencial não encontrada"}), 404
        except AlreadyClaimedError:
            return jsonify({"error": "Credencial já reivindicada"}), 409
        except Exception as e:
            print(f"API error: {e}")
            return jsonify({"error": "Erro interno do servidor"}), 500
    return decorated


# ─── Endpoints ────────────────────────────────────────────────────────────────

@api_bp.route('/credentials/<claim_id>', methods=['GET'])
@handle_errors
def get_credential(claim_id: str):
    """Get a honey credential by claim ID."""
    import json as json_module
    from utils.database import get_supabase_client
    supabase = get_supabase_client()
    result = supabase.table('honey_credentials') \
        .select('*') \
        .eq('claim_id', claim_id) \
        .execute()

    if not result.data:
        raise ClaimNotFoundError()

    row = result.data[0]
    # Parse JSON string to dict (since credential_json is now TEXT)
    credential = json_module.loads(row['credential_json']) if isinstance(row['credential_json'], str) else row['credential_json']
    return jsonify({"success": True, "data": credential})


@api_bp.route('/credentials/<claim_id>/qr-verify', methods=['GET'])
@handle_errors
def qr_verify(claim_id: str):
    """Return a QR code PNG containing the verify URL for the credential."""
    import io
    import qrcode
    from flask import send_file
    from utils.database import get_supabase_client

    supabase = get_supabase_client()
    result = supabase.table('honey_credentials') \
        .select('claim_id') \
        .eq('claim_id', claim_id) \
        .execute()

    if not result.data:
        raise ClaimNotFoundError()

    verify_url = request.host_url.rstrip('/') + f'/verify?claim={claim_id}'

    qr = qrcode.QRCode(
        box_size=8,
        border=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M
    )
    qr.add_data(verify_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#333333', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    return send_file(buf, mimetype='image/png')


@api_bp.route('/credentials/<claim_id>/claim', methods=['POST'])
@handle_errors
def claim_credential(claim_id: str):
    """Mark a honey credential as claimed by the beekeeper."""
    from utils.database import get_supabase_client
    from datetime import datetime, timezone

    supabase = get_supabase_client()
    result = supabase.table('honey_credentials') \
        .select('claimed') \
        .eq('claim_id', claim_id) \
        .execute()

    if not result.data:
        raise ClaimNotFoundError()

    # Idempotent: update claimed status even if already claimed
    if not result.data[0]['claimed']:
        supabase.table('honey_credentials').update({
            'claimed': True,
            'claimed_at': datetime.now(timezone.utc).isoformat(),
        }).eq('claim_id', claim_id).execute()

    return jsonify({"success": True, "data": {"message": "Credencial reivindicada com sucesso"}})


@api_bp.route('/credentials/verify', methods=['POST'])
@handle_errors
def verify_credential():
    """
    Verify a credential's signature.

    Body (JSON): { "credential": {...} }

    Returns:
        { "valid": true/false, "message": "..." }
    """
    data = request.get_json(silent=True) or {}
    credential = data.get('credential')

    if not credential:
        return jsonify({"error": "Nenhuma credencial fornecida"}), 400

    issuer_did = credential.get('issuer')
    if not issuer_did:
        return jsonify({"error": "Credencial inválida: emissor ausente"}), 400

    from utils.did import fetch_did_document
    from utils.crypto import verify_credential_signature

    did_doc = fetch_did_document(issuer_did)
    public_key = did_doc['verificationMethod'][0]['publicKeyMultibase']
    is_valid = verify_credential_signature(credential, public_key)

    return jsonify({
        "valid": is_valid,
        "message": "Credencial válida" if is_valid else "Assinatura inválida"
    })


@api_bp.route('/recover', methods=['POST'])
@handle_errors
def recover_credentials():
    """
    Recover all honey credentials issued to a beekeeper's email.

    Body (JSON): { "email": "apicultor@example.com" }
    """
    import json as json_module

    data = request.get_json(silent=True) or {}
    email = data.get('email', '').strip()

    if not email:
        return jsonify({"error": "E-mail é obrigatório"}), 400

    from utils.database import get_supabase_client
    supabase = get_supabase_client()
    result = supabase.table('honey_credentials') \
        .select('credential_json, claim_id, issued_at') \
        .eq('beekeeper_email', email) \
        .execute()

    # Parse JSON strings to objects (credential_json is stored as TEXT)
    credentials = []
    for row in (result.data or []):
        cred_json = row['credential_json']
        # Parse if it's a string, otherwise use as-is
        credential = json_module.loads(cred_json) if isinstance(cred_json, str) else cred_json
        credentials.append(credential)

    return jsonify({"success": True, "data": {"credentials": credentials}})


@api_bp.route('/credentials/status', methods=['GET'])
@handle_errors
def get_credentials_status():
    """
    Get claim status for all credentials (for dashboard real-time updates).

    Returns: {"claim_id": true/false, ...}
    """
    from utils.database import get_supabase_client
    supabase = get_supabase_client()
    result = supabase.table('honey_credentials') \
        .select('claim_id, claimed') \
        .execute()

    status_map = {row['claim_id']: row['claimed'] for row in (result.data or [])}

    return jsonify({"success": True, "data": status_map})
