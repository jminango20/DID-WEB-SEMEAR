"""
Admin panel routes — CoopamelWallet.

Provides a web interface for the cooperative admin to:
- Log in with admin credentials
- View all issued honey credentials
- Navigate to beekeeper management
- Navigate to honey credential issuance

All routes require admin authentication via Flask session.
"""

import io
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify, send_file

from config import config

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def require_admin(f):
    """Decorator: redirect to login if not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page."""
    if session.get('admin_logged_in'):
        return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if username == config.ADMIN_USERNAME and password == config.ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Credenciais incorretas', 'error')

    return render_template('admin/login.html')


@admin_bp.route('/logout')
def logout():
    """Clear admin session."""
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin.login'))


@admin_bp.route('/')
@admin_bp.route('/dashboard')
@require_admin
def dashboard():
    """Admin dashboard showing recent honey credentials and beekeeper stats."""
    from utils.database import get_supabase_client
    try:
        supabase = get_supabase_client()
        result = supabase.table('honey_credentials') \
            .select('claim_id, beekeeper_name, beekeeper_email, batch_number, issued_at, claimed') \
            .order('issued_at', desc=True) \
            .execute()
        credentials = result.data or []
    except Exception as e:
        flash(f'Erro no banco de dados: {str(e)}', 'error')
        credentials = []

    try:
        supabase = get_supabase_client()
        bk_result = supabase.table('beekeepers') \
            .select('id, name, approved') \
            .execute()
        beekeepers = bk_result.data or []
        total_beekeepers = len(beekeepers)
        approved_beekeepers = sum(1 for b in beekeepers if b.get('approved'))
    except Exception:
        total_beekeepers = 0
        approved_beekeepers = 0

    return render_template(
        'admin/dashboard.html',
        credentials=credentials,
        total_beekeepers=total_beekeepers,
        approved_beekeepers=approved_beekeepers
    )


@admin_bp.route('/qr/<claim_id>')
@require_admin
def qr_code(claim_id: str):
    """Return a QR code PNG for the given claim URL."""
    import qrcode

    claim_url = request.host_url.rstrip('/') + f'/wallet/claim/{claim_id}'

    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(claim_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#333333', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    return send_file(buf, mimetype='image/png')
