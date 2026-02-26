"""
Beekeeper registration and management routes.

Provides:
    GET/POST /beekeepers/register          - Registration form
    GET      /beekeepers/list              - List all beekeepers (admin only)
    POST     /beekeepers/<id>/approve      - Approve a beekeeper
    POST     /beekeepers/<id>/reject       - Reject/delete a beekeeper
"""

from flask import Blueprint, request, jsonify, render_template, session, redirect, url_for, flash
from functools import wraps

beekeepers_bp = Blueprint('beekeepers', __name__)


def require_admin(f):
    """Decorator: redirect to login if not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated


@beekeepers_bp.route('/beekeepers/register', methods=['GET', 'POST'])
def register():
    """
    GET: Render the beekeeper registration form.
    POST: Validate form data, generate DID, insert into DB, redirect to list.

    Form fields:
        name  — full name (e.g. "João Silva")
        email — beekeeper email (must be unique in beekeepers table)
        cpf   — Brazilian tax ID (must be unique in beekeepers table)

    POST flow:
        1. Validate all fields are present
        2. Check email and CPF are not already registered (query DB)
        3. Query existing slugs from DB (for conflict avoidance)
        4. Call register_beekeeper_did(name, existing_slugs) - {did, slug, ...}
        5. Insert into beekeepers table (approved=False, did=..., slug=...)
        6. Flash success message, redirect to /beekeepers/list
    """
    if request.method == 'GET':
        return render_template('beekeepers/register.html')

    # POST — implement registration logic
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    cpf = request.form.get('cpf', '').strip()

    if not all([name, email, cpf]):
        flash('Todos os campos são obrigatórios', 'error')
        return render_template('beekeepers/register.html')

    from utils.database import get_supabase_client
    from utils.did_multipath import register_beekeeper_did

    try:
        supabase = get_supabase_client()

        # Check uniqueness
        existing_email = supabase.table('beekeepers').select('id').eq('email', email).execute()
        if existing_email.data:
            flash('Este e-mail já está registrado', 'error')
            return render_template('beekeepers/register.html')

        existing_cpf = supabase.table('beekeepers').select('id').eq('cpf', cpf).execute()
        if existing_cpf.data:
            flash('Este CPF já está registrado', 'error')
            return render_template('beekeepers/register.html')

        # Get existing slugs for conflict avoidance
        slugs_result = supabase.table('beekeepers').select('slug').execute()
        existing_slugs = [row['slug'] for row in (slugs_result.data or [])]

        # Generate DID artifacts
        did_info = register_beekeeper_did(name, existing_slugs)

        # Auto-approve if registered by admin, otherwise pending
        is_admin = session.get('admin_logged_in', False)
        approved = is_admin

        # Insert into DB
        supabase.table('beekeepers').insert({
            'name': name,
            'email': email,
            'cpf': cpf,
            'slug': did_info['slug'],
            'did': did_info['did'],
            'approved': approved,
        }).execute()

        if is_admin:
            flash(f'✓ Apicultor {name} registrado e aprovado com sucesso.', 'success')
        else:
            flash(f'✓ Apicultor {name} registrado com sucesso. Aguardando aprovação do administrador.', 'success')
        return redirect(url_for('beekeepers.register'))

    except Exception as e:
        flash(f'Erro ao registrar: {str(e)}', 'error')
        return render_template('beekeepers/register.html')


@beekeepers_bp.route('/beekeepers/list')
@require_admin
def list_beekeepers():
    """
    Query all beekeepers from DB and render the list template.

    Template receives:
        beekeepers — list of dicts from supabase (all columns)
    """
    from utils.database import get_supabase_client
    try:
        supabase = get_supabase_client()
        result = supabase.table('beekeepers') \
            .select('*') \
            .order('created_at', desc=True) \
            .execute()
        beekeepers = result.data or []
    except Exception as e:
        flash(f'Erro no banco de dados: {str(e)}', 'error')
        beekeepers = []
    return render_template('beekeepers/list.html', beekeepers=beekeepers)


@beekeepers_bp.route('/beekeepers/<beekeeper_id>/approve', methods=['POST'])
@require_admin
def approve(beekeeper_id: str):
    """
    Set approved=True in DB for beekeeper_id.

    After updating, redirect back to the list.
    """
    from utils.database import get_supabase_client
    supabase = get_supabase_client()
    supabase.table('beekeepers').update({'approved': True}).eq('id', beekeeper_id).execute()
    flash('Apicultor aprovado', 'success')
    return redirect(url_for('beekeepers.list_beekeepers'))


@beekeepers_bp.route('/beekeepers/<beekeeper_id>/reject', methods=['POST'])
@require_admin
def reject(beekeeper_id: str):
    """
    Set approved=False in DB for beekeeper_id.
    (Does NOT delete the beekeeper — just marks as not approved.)

    After updating, redirect back to the list.

    Note from design decisions:
        "Beekeeper disapproved after issuance: Existing credentials remain valid;
         only blocks NEW issuance."
    """
    from utils.database import get_supabase_client
    supabase = get_supabase_client()
    supabase.table('beekeepers').update({'approved': False}).eq('id', beekeeper_id).execute()
    flash('Apicultor desaprovado', 'success')
    return redirect(url_for('beekeepers.list_beekeepers'))
