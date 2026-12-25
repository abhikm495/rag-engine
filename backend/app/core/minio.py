"""
MinIO object storage
====================
MinIO is an S3-compatible open-source object store.
This project uses it for uploaded source documents (PDF, Word, Markdown, TXT, etc.).

Object storage vs filesystem:
- Objects are organized by bucket/key and scale out naturally
- Keys are paths, e.g. "kb_1/document.pdf" under knowledge base 1
- Suited for large unstructured blobs vs storing files in DB or local disk
"""

import logging
from minio import Minio
from app.core.config import settings

logger = logging.getLogger(__name__)


def get_minio_client() -> Minio:
    """
    Create and return a MinIO client instance.

    Each call creates a new client (clients are lightweight).
    secure=False uses HTTP instead of HTTPS, typical for local dev.

    Returns:
        Minio: configured MinIO client
    """
    logger.debug("Creating MinIO client instance")
    return Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=False,  # Prefer True (HTTPS) in production
    )


def init_minio():
    """
    Initialize MinIO: ensure the documents bucket exists, create if missing.

    Called at app startup (main.py lifespan) using MINIO_BUCKET_NAME (default "documents").
    """
    client = get_minio_client()
    logger.info(f"Checking whether bucket {settings.MINIO_BUCKET_NAME} exists.")
    if not client.bucket_exists(settings.MINIO_BUCKET_NAME):
        logger.info(f"Bucket {settings.MINIO_BUCKET_NAME} missing; creating bucket.")
        client.make_bucket(settings.MINIO_BUCKET_NAME)
    else:
        logger.info(f"Bucket {settings.MINIO_BUCKET_NAME} already exists.")