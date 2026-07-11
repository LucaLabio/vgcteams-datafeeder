from pathlib import Path

from supabase import Client, create_client

from config import Configurations
from utils.logger import get_logger

_CONFIGS = Configurations()


def _build_storage_client() -> Client:
    return create_client(_CONFIGS.SUPABASE_URL, _CONFIGS.SUPABASE_SERVICE_ROLE_KEY)


def upload_run_log(log_file_path: Path) -> None:
    if _CONFIGS.SUPABASE_SERVICE_ROLE_KEY.startswith("your_service_role_key"):
        get_logger.warn("Skipping log upload: SUPABASE_SERVICE_ROLE_KEY is not configured")
        return
    if not log_file_path.exists():
        get_logger.warn(f"Log file not found for upload: {log_file_path}")
        return
    object_name = f"{_CONFIGS.LOGS_PREFIX}/{log_file_path.name}"
    file_bytes = log_file_path.read_bytes()
    client = _build_storage_client()
    client.storage.from_(_CONFIGS.LOGS_BUCKET).upload(
        path=object_name,
        file=file_bytes,
        file_options={"content-type": "text/plain", "upsert": "true"},
    )
    get_logger.info(
        f"Uploaded run log to '{_CONFIGS.LOGS_BUCKET}/{object_name}'"
    )
