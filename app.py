"""
Main Flask application entry point — CoopamelWallet (DID-WEB-SEMEAR).

Usage:
    python app.py
"""

import os
from flask import Flask, jsonify
from flask_cors import CORS

from config import config


def create_app() -> Flask:
    """
    Application factory function.

    Creates a configured Flask application with all blueprints registered.
    """

    app = Flask(__name__)

    app.secret_key = config.SECRET_KEY
    app.config['ENV'] = config.ENV
    app.config['DEBUG'] = config.DEBUG

    # Enable CORS for API, DID, and verifier routes
    CORS(app, resources={
        r"/api/*": {"origins": "*"},
        r"/.well-known/*": {"origins": "*"},
        r"/apicultores/*": {"origins": "*"},
        r"/verify/*": {"origins": "*"}
    })

    # DID routes (cooperative + beekeeper DIDs)
    from routes.did_routes import did_bp
    app.register_blueprint(did_bp)

    # Admin routes
    from routes.admin_routes import admin_bp
    from routes.api_routes import api_bp
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    # Beekeeper management routes
    from routes.beekeepers_routes import beekeepers_bp
    app.register_blueprint(beekeepers_bp)

    # Honey credential issuance routes
    from routes.honey_routes import honey_bp
    app.register_blueprint(honey_bp)

    # Wallet routes
    from routes.wallet_routes import wallet_bp
    app.register_blueprint(wallet_bp)

    # Verifier routes
    from routes.verifier_routes import verifier_bp
    app.register_blueprint(verifier_bp)

    @app.route('/health')
    def health():
        """Health check endpoint."""
        return jsonify({"status": "ok", "did": config.DID_METHOD})

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({"error": "Internal server error"}), 500

    return app


def ensure_keys_exist() -> None:
    private_key_b64 = os.getenv('PRIVATE_KEY_B64')

    if private_key_b64:
        import base64 as _b64
        from cryptography.hazmat.primitives import serialization as _ser
        os.makedirs('keys/cooperativa', exist_ok=True)
        private_pem = _b64.b64decode(private_key_b64)
        with open(config.COOPERATIVE_PRIVATE_KEY, 'wb') as f:
            f.write(private_pem)
        private_key = _ser.load_pem_private_key(private_pem, password=None)
        public_pem = private_key.public_key().public_bytes(
            encoding=_ser.Encoding.PEM,
            format=_ser.PublicFormat.SubjectPublicKeyInfo
        )
        with open(config.COOPERATIVE_PUBLIC_KEY, 'wb') as f:
            f.write(public_pem)
        print("Cooperative keys restored from PRIVATE_KEY_B64 environment variable.")

    elif not os.path.exists(config.COOPERATIVE_PRIVATE_KEY):
        from generate_keys import generate_ed25519_keypair
        print("Cooperative keys not found — generating on first startup...")
        generate_ed25519_keypair()


ensure_keys_exist()
app = create_app()

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=config.DEBUG)
