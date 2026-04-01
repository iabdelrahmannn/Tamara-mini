import os

# Must be set before any app module is imported so db.py picks up the right engine.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("API_KEY", "dev-secret-key")
