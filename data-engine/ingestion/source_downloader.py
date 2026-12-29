
import logging
import re
import time

from pathlib import Path
from urllib.parse import urlparse

import requests

from config.settings import (
    INDIA_RAW_DIR,
    GLOBAL_RAW_DIR,
    SUPPORTED_FILE_FORMATS,
)


APPROVED_DOMAINS = {
    "cea.nic.in",
    "www.cea.nic.in",
    "npp.gov.in",
    "www.npp.gov.in",
    "grid-india.in",
    "www.grid-india.in",
    "ember-energy.org",
    "www.ember-energy.org",
    "files.ember-energy.org",
    "iea.org",
    "www.iea.org",
    "data.worldbank.org",
    "www.data.worldbank.org",
}

MAX_DOWNLOAD_SIZE = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024
MAX_RETRIES = 3
CONNECT_TIMEOUT = 15
READ_TIMEOUT = 120

logger = logging.getLogger("infrawise.downloader")


def _validate_hostname(url: str) -> str:
    """Validate HTTPS and approved hostname."""

    parsed = urlparse(url)

    if parsed.scheme.lower() != "https":
        raise ValueError("Only HTTPS download URLs are permitted.")

    if not parsed.hostname:
        raise ValueError("Download URL has no hostname.")

    hostname = parsed.hostname.lower()

    if hostname not in APPROVED_DOMAINS:
        raise ValueError(
            f"Source domain is not approved: {hostname}"
        )

    if parsed.username or parsed.password:
        raise ValueError("Credentials inside URLs are not permitted.")

    if parsed.port not in (None, 443):
        raise ValueError("Only the standard HTTPS port is permitted.")

    return hostname


def validate_download_url(url: str) -> None:
    """Validate HTTPS URL, approved domain and file extension."""

    if not isinstance(url, str) or not url.strip():
        raise ValueError("A valid download URL is required.")

    parsed = urlparse(url)
    _validate_hostname(url)

    if not parsed.path or parsed.path.endswith("/"):
        raise ValueError("Download URL must include a file path.")

    extension = Path(parsed.path).suffix.lower()

    if extension not in SUPPORTED_FILE_FORMATS:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )


def _validate_filename(filename: str) -> str:
    """Validate and normalize a safe destination filename."""

    if not isinstance(filename, str):
        raise ValueError("Filename must be a string.")

    filename = filename.strip()

    if (
        not filename
        or filename in {".", ".."}
        or Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
    ):
        raise ValueError("Filename must be a simple file name.")

    if not re.fullmatch(r"[A-Za-z0-9._-]+", filename):
        raise ValueError(
            "Filename may contain only letters, numbers, dots, "
            "underscores and hyphens."
        )

    if filename.startswith("."):
        raise ValueError("Hidden filenames are not permitted.")

    if Path(filename).suffix.lower() not in SUPPORTED_FILE_FORMATS:
        raise ValueError("Filename has an unsupported extension.")

    return filename


def _validate_redirect(response: requests.Response) -> None:
    """Reject redirects to domains outside the approved list."""

    final_url = response.url

    try:
        _validate_hostname(final_url)
    except ValueError as exc:
        raise ValueError(
            f"Download redirected to an unapproved destination: "
            f"{final_url}"
        ) from exc


def _validate_content_type(content_type: str) -> None:
    """Reject obvious HTML and non-download responses."""

    content_type = content_type.lower().split(";")[0].strip()

    rejected_types = {
        "text/html",
        "application/xhtml+xml",
    }

    if content_type in rejected_types:
        raise ValueError(
            "The URL returned HTML, not a data file."
        )


def _validate_file_signature(
    file_path: Path,
    extension: str,
) -> None:
    """Perform basic file-signature checks for common formats."""

    with file_path.open("rb") as file:
        header = file.read(16)

    if not header:
        raise ValueError("Downloaded file is empty.")

    signatures = {
        ".pdf": lambda data: data.startswith(b"%PDF-"),
        ".zip": lambda data: data.startswith(b"PK"),
        ".xlsx": lambda data: data.startswith(b"PK"),
        ".xlsm": lambda data: data.startswith(b"PK"),
    }

    checker = signatures.get(extension.lower())

    if checker and not checker(header):
        raise ValueError(
            f"Downloaded file does not match expected "
            f"{extension} file signature."
        )

    if header.lstrip().lower().startswith(
        (b"<!doctype html", b"<html", b"<head")
    ):
        raise ValueError(
            "Downloaded content appears to be an HTML page."
        )


def _get_destination_directory(scope: str) -> Path:
    """Return the correct raw-data directory."""

    normalized_scope = scope.strip().upper()

    if normalized_scope == "INDIA":
        return INDIA_RAW_DIR

    if normalized_scope == "GLOBAL":
        return GLOBAL_RAW_DIR

    raise ValueError("Scope must be INDIA or GLOBAL.")


def _download_once(
    url: str,
    temporary_file: Path,
) -> None:
    """Perform one streaming download attempt."""

    with requests.get(
        url,
        stream=True,
        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
        allow_redirects=True,
        headers={
            "User-Agent": "INFRAWISE-Data-Platform/1.0",
            "Accept": "*/*",
        },
    ) as response:

        response.raise_for_status()

        _validate_redirect(response)

        content_type = response.headers.get(
            "Content-Type", ""
        )

        _validate_content_type(content_type)

        content_length = response.headers.get("Content-Length")

        if content_length:
            try:
                expected_size = int(content_length)
            except ValueError:
                raise ValueError(
                    "Invalid Content-Length response header."
                )

            if expected_size < 0 or expected_size > MAX_DOWNLOAD_SIZE:
                raise ValueError(
                    "Download exceeds the permitted size limit."
                )

        downloaded_size = 0

        with temporary_file.open("wb") as file:
            for chunk in response.iter_content(
                chunk_size=CHUNK_SIZE
            ):
                if not chunk:
                    continue

                downloaded_size += len(chunk)

                if downloaded_size > MAX_DOWNLOAD_SIZE:
                    raise ValueError(
                        "Download exceeded the maximum permitted size."
                    )

                file.write(chunk)

            file.flush()

        if downloaded_size == 0:
            raise ValueError("Downloaded file is empty.")

        if content_length and downloaded_size != expected_size:
            raise ValueError(
                "Downloaded size does not match Content-Length."
            )


def download_source_file(
    url: str,
    scope: str,
    filename: str,
) -> Path:
    """
    Download a source file into the appropriate raw folder.

    Returns the completed destination Path.
    """

    validate_download_url(url)

    safe_filename = _validate_filename(filename)

    destination_dir = _get_destination_directory(scope)

    destination_dir.mkdir(parents=True, exist_ok=True)

    destination = destination_dir / safe_filename

    temporary_file = destination.with_name(
        f".{destination.name}.download.part"
    )

    extension = destination.suffix.lower()

    print(f"\nINFRAWISE SOURCE DOWNLOAD")
    print("=" * 50)
    print("Source:", url)
    print("Scope:", scope.strip().upper())
    print("Destination:", destination)

    last_error = None

    try:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                print(
                    f"Download attempt {attempt}/{MAX_RETRIES}"
                )

                if temporary_file.exists():
                    temporary_file.unlink()

                _download_once(url, temporary_file)

                _validate_file_signature(
                    temporary_file,
                    extension,
                )

                temporary_file.replace(destination)

                print("\nDownload completed successfully.")
                print("File:", destination)
                print(
                    "Size:",
                    destination.stat().st_size,
                    "bytes",
                )

                return destination

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError,
            ) as exc:
                last_error = exc

                logger.warning(
                    "Download attempt %s failed: %s",
                    attempt,
                    exc,
                )

                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)

            except Exception:
                raise

        raise RuntimeError(
            f"Download failed after {MAX_RETRIES} attempts: "
            f"{last_error}"
        ) from last_error

    finally:
        if temporary_file.exists():
            temporary_file.unlink()


if __name__ == "__main__":
    print("INFRAWISE SOURCE DOWNLOADER")
    print("=" * 45)

    print("Approved domains:", len(APPROVED_DOMAINS))
    print("Supported formats:", SUPPORTED_FILE_FORMATS)
    print("Maximum size:", MAX_DOWNLOAD_SIZE, "bytes")
    print("Retry attempts:", MAX_RETRIES)

    test_url = (
        "https://files.ember-energy.org/"
        "public-downloads/generation/outputs/"
        "release_generation_yearly_global.csv"
    )

    try:
        validate_download_url(test_url)
        print("Ember URL validation: PASSED")
    except ValueError as error:
        print("Ember URL validation: FAILED")
        print(error)

    print("\nSOURCE DOWNLOADER READY")
