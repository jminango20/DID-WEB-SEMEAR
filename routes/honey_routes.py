"""
Honey credential issuance routes.

Provides:
    GET/POST /honey/issue   - Issue a honey credential to an approved beekeeper
"""

from functools import wraps
from flask import Blueprint, request, render_template, redirect, url_for, session, flash

honey_bp = Blueprint('honey', __name__)


def require_admin(f):
    """Decorator: redirect to login if not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated


@honey_bp.route('/honey/issue', methods=['GET', 'POST'])
@require_admin
def issue():
    """
    GET: Query all APPROVED beekeepers from DB, render honey/issue.html with dropdown.
    POST: Validate form, create honey credential, store in DB, return claim URL.

    GET — template receives:
        beekeepers — list of approved beekeepers [{id, name, email, did, slug}, ...]

    POST form fields:
        beekeeper_id    — UUID of selected beekeeper (must be approved — validate in backend!)
        batch_number    — e.g. "LOTE-2024-001"
        harvest_date    — date string (YYYY-MM-DD)
        location        — place name, e.g. "Serra da Canastra, MG"
        latitude        — float (optional)
        longitude       — float (optional)
        floral_type     — e.g. "Silvestre", "Eucalipto", "Laranjeira"
        quantity_kg     — float
        moisture        — e.g. "17.5%"
        hmf             — Hydroxymethylfurfural, e.g. "12 mg/kg"
        quality_score   — integer 0-100
        organic_certified — checkbox ("on" or missing)
        organic_standard  — e.g. "IBD Certificações"
        sustainable     — checkbox ("on" or missing)

    POST flow:
        1. Validate required fields (beekeeper_id, batch_number, harvest_date, location, floral_type, quantity_kg)
        2. Fetch beekeeper from DB by beekeeper_id — verify approved=True (backend check!)
        3. Call create_honey_credential(...) - (credential, claim_id, blockchain_hash)
        4. Insert into honey_credentials table (all fields + credential_json)
        5. Build claim_url = host + /wallet/claim/{claim_id}
        6. Flash success message with claim URL, redirect to admin.dashboard

    Security note:
        Always re-verify approved=True from DB in POST, even if frontend only shows
        approved beekeepers. Frontend filtering is UX, backend check is security.

    TODO: implement
    """
    if request.method == 'GET':
        # Query approved beekeepers from DB and pass to template
        from utils.database import get_supabase_client
        supabase = get_supabase_client()
        result = supabase.table('beekeepers') \
            .select('id, name, email, did, slug') \
            .eq('approved', True) \
            .order('name') \
            .execute()
        beekeepers = result.data or []
        return render_template('honey/issue.html', beekeepers=beekeepers)

    # POST — implement issuance logic
    beekeeper_id = request.form.get('beekeeper_id', '').strip()
    batch_number = request.form.get('batch_number', '').strip()
    harvest_date = request.form.get('harvest_date', '').strip()
    location = request.form.get('location', '').strip()

    # Convert to int if whole number, to match JavaScript JSON behavior
    latitude_raw = float(request.form.get('latitude') or 0)
    latitude = int(latitude_raw) if latitude_raw == int(latitude_raw) else latitude_raw

    longitude_raw = float(request.form.get('longitude') or 0)
    longitude = int(longitude_raw) if longitude_raw == int(longitude_raw) else longitude_raw

    floral_type = request.form.get('floral_type', '').strip()

    quantity_kg_raw = float(request.form.get('quantity_kg') or 0)
    quantity_kg = int(quantity_kg_raw) if quantity_kg_raw == int(quantity_kg_raw) else quantity_kg_raw

    # Quality analysis fields as numbers (no units)
    moisture_raw = float(request.form.get('moisture') or 0)
    moisture = int(moisture_raw) if moisture_raw == int(moisture_raw) else moisture_raw

    hmf_raw = float(request.form.get('hmf') or 0)
    hmf = int(hmf_raw) if hmf_raw == int(hmf_raw) else hmf_raw

    quality_score = int(request.form.get('quality_score') or 0)
    organic_certified = request.form.get('organic_certified') == 'on'
    organic_standard = request.form.get('organic_standard', '').strip()
    sustainable = request.form.get('sustainable') == 'on'

    # Validate required fields
    if not all([beekeeper_id, batch_number, harvest_date, location, floral_type]):
        flash('Campos obrigatórios faltando', 'error')
        return redirect(url_for('honey.issue'))

    try:
        from utils.database import get_supabase_client
        from utils.credential_honey import create_honey_credential

        supabase = get_supabase_client()

        # Fetch and validate beekeeper (backend security check)
        bk_result = supabase.table('beekeepers') \
            .select('*') \
            .eq('id', beekeeper_id) \
            .eq('approved', True) \
            .execute()

        if not bk_result.data:
            flash('Apicultor não encontrado ou não aprovado', 'error')
            return redirect(url_for('honey.issue'))

        bk = bk_result.data[0]

        # Create honey credential
        credential, claim_id, blockchain_hash = create_honey_credential(
            beekeeper_did=bk['did'],
            beekeeper_name=bk['name'],
            beekeeper_email=bk['email'],
            batch_number=batch_number,
            harvest_date=harvest_date,
            location=location,
            latitude=latitude,
            longitude=longitude,
            floral_type=floral_type,
            quantity_kg=quantity_kg,
            moisture=moisture,
            hmf=hmf,
            quality_score=quality_score,
            organic_certified=organic_certified,
            organic_standard=organic_standard,
            sustainable=sustainable,
        )

        # Store in DB
        import json as json_module
        # Convert credential to JSON string to preserve exact formatting (avoid JSONB normalization)
        credential_str = json_module.dumps(credential, sort_keys=True, separators=(',', ':'))

        supabase.table('honey_credentials').insert({
            'claim_id': claim_id,
            'beekeeper_id': beekeeper_id,
            'beekeeper_name': bk['name'],
            'beekeeper_email': bk['email'],
            'beekeeper_did': bk['did'],
            'batch_number': batch_number,
            'harvest_date': harvest_date,
            'location': location,
            'latitude': latitude or None,
            'longitude': longitude or None,
            'floral_type': floral_type,
            'quantity_kg': quantity_kg,
            'moisture': moisture,
            'hmf': hmf,
            'quality_score': quality_score,
            'organic_certified': organic_certified,
            'organic_standard': organic_standard,
            'sustainable': sustainable,
            'blockchain_hash': blockchain_hash,
            'credential_json': credential_str,
        }).execute()

        claim_url = request.host_url.rstrip('/') + f'/wallet/claim/{claim_id}'
        flash(f'Credencial emitida! URL de reclamo: {claim_url}', 'success')
        return redirect(url_for('admin.dashboard'))

    except Exception as e:
        flash(f'Erro ao emitir credencial: {str(e)}', 'error')
        return redirect(url_for('honey.issue'))
