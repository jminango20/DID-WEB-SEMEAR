import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Central configuration object for the application."""

    # Flask
    SECRET_KEY: str = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')
    ENV: str = os.getenv('FLASK_ENV', 'development')
    DEBUG: bool = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

    # DID — Cooperative identity
    DID_WEB_DOMAIN: str = os.getenv('DID_WEB_DOMAIN', 'coopamel.app')
    DID_METHOD: str = f"did:web:{os.getenv('DID_WEB_DOMAIN', 'coopamel.app')}"
    BASE_URL: str = f"https://{os.getenv('DID_WEB_DOMAIN', 'coopamel.app')}"

    # Cooperative key file paths (used for signing all credentials)
    PRIVATE_KEY_PATH: str = os.getenv('PRIVATE_KEY_PATH', 'keys/cooperativa/private_key.pem')
    PUBLIC_KEY_PATH: str = os.getenv('PUBLIC_KEY_PATH', 'keys/cooperativa/public_key.pem')

    # Aliases for clarity in code that uses cooperative keys
    COOPERATIVE_PRIVATE_KEY: str = os.getenv('PRIVATE_KEY_PATH', 'keys/cooperativa/private_key.pem')
    COOPERATIVE_PUBLIC_KEY: str = os.getenv('PUBLIC_KEY_PATH', 'keys/cooperativa/public_key.pem')

    # Admin credentials (POC only)
    ADMIN_USERNAME: str = os.getenv('ADMIN_USERNAME', 'admin')
    ADMIN_PASSWORD: str = os.getenv('ADMIN_PASSWORD', 'admin123')

    # Supabase
    SUPABASE_URL: str = os.getenv('SUPABASE_URL', '')
    SUPABASE_KEY: str = os.getenv('SUPABASE_KEY', '')

config = Config()
