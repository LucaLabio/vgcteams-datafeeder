import re
import time
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from config import Configurations
from services.sanitizer import clean_sheet_dataframe
from utils.logger import get_logger

_CONFIGS = Configurations()

_RETRY_COUNT = 3
_RETRY_BACKOFF_SECONDS = 2.0


@dataclass(frozen=True)
class SheetTab:
    title: str
    sheet_id: str = ""


def _fetch_with_retries(client: httpx.Client, url: str) -> str:
    last_error: Exception | None = None
    for attempt in range(1, _RETRY_COUNT + 1):
        try:
            response = client.get(url, timeout=60.0, follow_redirects=True)
            response.raise_for_status()
            return response.text
        except httpx.HTTPError as exc:
            last_error = exc
            get_logger.warn(
                f"HTTP request failed (attempt {attempt}/{_RETRY_COUNT}) for {url}: {exc}"
            )
            if attempt < _RETRY_COUNT:
                time.sleep(_RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"Failed to fetch {url}") from last_error


def discover_sheet_tabs(client: httpx.Client) -> list[SheetTab]:
    edit_url = (
        f"https://docs.google.com/spreadsheets/d/{_CONFIGS.SPREADSHEET_ID}/edit"
    )
    html = _fetch_with_retries(client, edit_url)
    captions = re.findall(
        r'docs-sheet-tab-caption[^>]*>([^<]+)</div>',
        html,
    )
    tabs = [SheetTab(title=caption.strip()) for caption in captions if caption.strip()]
    if not tabs:
        raise RuntimeError("No sheet tabs discovered from spreadsheet HTML")
    get_logger.debug(f"Discovered {len(tabs)} sheet tabs")
    return tabs


def _blacklist_comment(tab_title: str, blacklist: dict[str, str]) -> str | None:
    key = tab_title.strip().lower()
    if key in blacklist:
        return blacklist[key]
    for name, comment in blacklist.items():
        normalized_name = name.strip().lower()
        if key == normalized_name or key.startswith(f"{normalized_name} "):
            return comment
    return None


def filter_tabs_by_blacklist(
    tabs: list[SheetTab],
    blacklist: dict[str, str],
) -> list[SheetTab]:
    allowed: list[SheetTab] = []
    for tab in tabs:
        comment = _blacklist_comment(tab.title, blacklist)
        if comment is not None:
            get_logger.debug(f'Skipping "{tab.title}": {comment}')
            continue
        allowed.append(tab)
    return allowed


def download_sheet_csv(client: httpx.Client, tab: SheetTab) -> str:
    export_url = (
        f"https://docs.google.com/spreadsheets/d/{_CONFIGS.SPREADSHEET_ID}"
        f"/gviz/tq?tqx=out:csv&sheet={quote(tab.title)}"
    )
    get_logger.debug(f"Downloading CSV for tab '{tab.title}'")
    return _fetch_with_retries(client, export_url)


def load_tab_rows(
    client: httpx.Client,
    tab: SheetTab,
) -> tuple[list[str], list[list[str]]]:
    csv_text = download_sheet_csv(client, tab)
    return clean_sheet_dataframe(csv_text, tab.title)
