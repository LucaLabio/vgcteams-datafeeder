import os
import re

from dotenv import load_dotenv

_VALID_LOG_LEVELS = frozenset({"debug", "info", "warn", "error"})
_IDENTIFIER_PATTERN = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_BUCKET_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


class Configurations:
    def __init__(self) -> None:
        load_dotenv()
        self.DATABASE_URL = self._require("DATABASE_URL")
        self.SHEET_URL = self._require("SHEET_URL")
        self.SPREADSHEET_ID = self._parse_spreadsheet_id(self.SHEET_URL)
        self.LOG_LEVEL = os.environ.get("LEVEL", "info").strip().lower()
        self.SUPABASE_URL = self._require("SUPABASE_URL")
        self.SUPABASE_SERVICE_ROLE_KEY = self._require(
            "SUPABASE_SERVICE_ROLE_KEY"
        )
        self.DB_SCHEMA = self._load_identifier("DB_SCHEMA", "public")
        self.TEAMS_TABLE = self._load_identifier("TEAMS_TABLE", "vgcteams")
        self.BLACKLIST_TABLE = self._load_identifier("BLACKLIST_TABLE", "blacklist")
        self.LOGS_BUCKET = self._load_bucket_name("LOGS_BUCKET", "logs")
        self.LOGS_PREFIX = self._load_storage_prefix("LOGS_PREFIX", "data_feeder")
        self.LOCAL_LOG_DIR = os.environ.get("LOCAL_LOG_DIR", "logs").strip() or "logs"
        self._validate_log_level()

    @property
    def TEAMS_TABLE_QUALIFIED(self) -> str:
        return f"{self.DB_SCHEMA}.{self.TEAMS_TABLE}"

    @property
    def BLACKLIST_TABLE_QUALIFIED(self) -> str:
        return f"{self.DB_SCHEMA}.{self.BLACKLIST_TABLE}"

    def _require(self, key: str) -> str:
        value = os.environ.get(key, "").strip()
        if not value:
            raise ValueError(f"Missing required environment variable: {key}")
        return value

    def _parse_spreadsheet_id(self, sheet_url: str) -> str:
        match = re.search(r"/d/([a-zA-Z0-9-_]+)", sheet_url)
        if not match:
            raise ValueError("SHEET_URL does not contain a valid spreadsheet ID")
        return match.group(1)

    def _validate_log_level(self) -> None:
        if self.LOG_LEVEL not in _VALID_LOG_LEVELS:
            valid = ", ".join(sorted(_VALID_LOG_LEVELS))
            raise ValueError(f"LEVEL must be one of: {valid}")

    def _load_identifier(self, key: str, default: str) -> str:
        value = os.environ.get(key, default).strip() or default
        if not _IDENTIFIER_PATTERN.fullmatch(value):
            raise ValueError(f"{key} must be a valid SQL identifier")
        return value

    def _load_bucket_name(self, key: str, default: str) -> str:
        value = os.environ.get(key, default).strip() or default
        if not _BUCKET_NAME_PATTERN.fullmatch(value):
            raise ValueError(f"{key} must be a valid storage bucket name")
        return value

    def _load_storage_prefix(self, key: str, default: str) -> str:
        value = os.environ.get(key, default).strip().strip("/") or default
        if ".." in value.split("/"):
            raise ValueError(f"{key} must not contain parent path segments")
        return value
