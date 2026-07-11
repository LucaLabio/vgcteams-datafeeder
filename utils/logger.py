import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

_UTC_MINUS_3 = timezone(timedelta(hours=-3))

_LEVEL_MAP = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warn": logging.WARNING,
    "error": logging.ERROR,
}

_LABEL_MAP = {
    logging.DEBUG: "debug",
    logging.INFO: "info",
    logging.WARNING: "warn",
    logging.ERROR: "error",
}


class _UtcMinus3Formatter(logging.Formatter):
    def formatTime(self, record: logging.LogRecord, datefmt: Optional[str] = None) -> str:
        dt = datetime.fromtimestamp(record.created, tz=_UTC_MINUS_3)
        return dt.strftime("%d/%m/%Y %H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        record.levelname = _LABEL_MAP.get(record.levelno, record.levelname.lower())
        timestamp = self.formatTime(record)
        return f"[{timestamp}] - [{record.levelname}]: {record.getMessage()}"


class AppLogger:
    def __init__(self) -> None:
        self._logger = logging.getLogger("vgcteams_datafeeder")
        self._logger.handlers.clear()
        self._logger.propagate = False
        self._log_file_path: Optional[Path] = None
        self._configured = False

    def configure(
        self,
        level: str,
        log_dir: Optional[Path] = None,
        source_slug: Optional[str] = None,
    ) -> Path:
        normalized = level.strip().lower()
        if normalized not in _LEVEL_MAP:
            valid = ", ".join(sorted(_LEVEL_MAP))
            raise ValueError(f"Invalid log level '{level}'. Must be one of: {valid}")

        self._logger.handlers.clear()
        self._logger.setLevel(_LEVEL_MAP[normalized])

        formatter = _UtcMinus3Formatter()
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        self._logger.addHandler(stream_handler)

        target_dir = log_dir or Path("logs")
        target_dir.mkdir(parents=True, exist_ok=True)
        run_id = datetime.now(tz=_UTC_MINUS_3).strftime("%Y%m%d_%H%M%S")
        if source_slug:
            self._log_file_path = target_dir / f"run_{source_slug}_{run_id}.log"
        else:
            self._log_file_path = target_dir / f"run_{run_id}.log"

        file_handler = logging.FileHandler(self._log_file_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        self._logger.addHandler(file_handler)

        self._configured = True
        return self._log_file_path

    @property
    def log_file_path(self) -> Optional[Path]:
        return self._log_file_path

    def debug(self, message: str) -> None:
        self._ensure_configured()
        self._logger.debug(message)

    def info(self, message: str) -> None:
        self._ensure_configured()
        self._logger.info(message)

    def warn(self, message: str) -> None:
        self._ensure_configured()
        self._logger.warning(message)

    def error(self, message: str) -> None:
        self._ensure_configured()
        self._logger.error(message)

    def _ensure_configured(self) -> None:
        if not self._configured:
            self.configure("info")


get_logger = AppLogger()


def configure_logger(
    level: str,
    log_dir: Optional[Path] = None,
    source_slug: Optional[str] = None,
) -> Path:
    return get_logger.configure(level=level, log_dir=log_dir, source_slug=source_slug)
