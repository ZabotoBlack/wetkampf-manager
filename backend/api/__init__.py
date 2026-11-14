"""HTTP + persistence layer for the competition workflow (``domain``).

The routes only translate requests into ``domain`` calls. Every accepted state
change is appended to a per-competition command journal and replayed on startup.
"""
from api.app import create_api

__all__ = ["create_api"]
