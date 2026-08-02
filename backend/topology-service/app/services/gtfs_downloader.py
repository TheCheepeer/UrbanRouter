"""GTFS Downloader — downloads and extracts GTFS ZIP files from configured sources."""

import io
import logging
import zipfile

import httpx

logger = logging.getLogger(__name__)

# Mandatory GTFS files that must be present in the ZIP
MANDATORY_FILES: set[str] = {
    "shapes.txt",
    "routes.txt",
    "stops.txt",
    "trips.txt",
    "stop_times.txt",
}

# Optional GTFS files — warn if absent but continue processing
OPTIONAL_FILES: set[str] = {
    "frequencies.txt",
    "calendar.txt",
    "calendar_dates.txt",
}

# All files we attempt to extract
ALL_TARGET_FILES: set[str] = MANDATORY_FILES | OPTIONAL_FILES

# Retry configuration
MAX_RETRIES: int = 3
BACKOFF_BASE_SECONDS: float = 2.0
REQUEST_TIMEOUT_SECONDS: float = 30.0


class GtfsDownloadError(Exception):
    """Raised when GTFS download fails after all retries."""

    pass


class GtfsValidationError(Exception):
    """Raised when the downloaded ZIP fails validation."""

    def __init__(self, message: str, missing_files: list[str] | None = None):
        super().__init__(message)
        self.missing_files = missing_files or []


class GtfsDownloader:
    """Downloads GTFS ZIP files and extracts relevant CSV contents.

    Implements HTTP download with retries and exponential backoff,
    ZIP integrity validation, and mandatory/optional file extraction.
    """

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        """Initialize the downloader.

        Args:
            client: Optional httpx.AsyncClient for dependency injection (testing).
                    If None, a new client is created per download call.
        """
        self._client = client

    async def download_and_extract(self, download_url: str) -> dict[str, str]:
        """Download a GTFS ZIP and extract file contents.

        Args:
            download_url: Fully resolved URL to download the GTFS ZIP from.

        Returns:
            Dictionary mapping filename (e.g. "shapes.txt") to its string content.

        Raises:
            GtfsDownloadError: If download fails after all retries.
            GtfsValidationError: If ZIP is corrupted or missing mandatory files.
        """
        logger.info(
            "Starting GTFS download",
            extra={"download_url": download_url},
        )

        zip_bytes = await self._download_with_retries(download_url)
        self._validate_zip(zip_bytes)
        contents = self._extract_files(zip_bytes)

        logger.info(
            "GTFS download and extraction completed",
            extra={
                "download_url": download_url,
                "extracted_files": list(contents.keys()),
                "total_files": len(contents),
            },
        )

        return contents

    async def _download_with_retries(self, url: str) -> bytes:
        """Download the ZIP file with retry logic.

        Implements 3 retries with exponential backoff (2s, 4s, 8s)
        and a 30s timeout per request.

        Args:
            url: URL to download from.

        Returns:
            Raw bytes of the downloaded ZIP file.

        Raises:
            GtfsDownloadError: If all retries are exhausted.
        """
        import asyncio

        last_error: Exception | None = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = await self._make_request(url)
                response.raise_for_status()

                logger.info(
                    "GTFS ZIP downloaded successfully",
                    extra={
                        "url": url,
                        "attempt": attempt,
                        "content_length": len(response.content),
                    },
                )
                return response.content

            except (httpx.HTTPStatusError, httpx.RequestError, httpx.TimeoutException) as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    backoff = BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    logger.warning(
                        "GTFS download attempt failed, retrying",
                        extra={
                            "url": url,
                            "attempt": attempt,
                            "max_retries": MAX_RETRIES,
                            "backoff_seconds": backoff,
                            "error": str(e),
                        },
                    )
                    await asyncio.sleep(backoff)
                else:
                    logger.error(
                        "GTFS download failed after all retries",
                        extra={
                            "url": url,
                            "attempts": MAX_RETRIES,
                            "error": str(e),
                        },
                    )

        raise GtfsDownloadError(
            f"Download failed after {MAX_RETRIES} attempts: {last_error}"
        )

    async def _make_request(self, url: str) -> httpx.Response:
        """Make a single HTTP GET request.

        Uses the injected client if available, otherwise creates a temporary one.

        Args:
            url: URL to request.

        Returns:
            httpx.Response object.
        """
        if self._client:
            return await self._client.get(url, timeout=REQUEST_TIMEOUT_SECONDS)

        async with httpx.AsyncClient() as client:
            return await client.get(url, timeout=REQUEST_TIMEOUT_SECONDS)

    def _validate_zip(self, zip_bytes: bytes) -> None:
        """Validate that the downloaded bytes form a valid ZIP archive.

        Args:
            zip_bytes: Raw bytes of the downloaded file.

        Raises:
            GtfsValidationError: If the file is not a valid ZIP or is corrupted.
        """
        if not zip_bytes:
            raise GtfsValidationError("Downloaded file is empty")

        buffer = io.BytesIO(zip_bytes)

        if not zipfile.is_zipfile(buffer):
            raise GtfsValidationError("Downloaded file is not a valid ZIP archive")

        # Reset buffer position after is_zipfile check
        buffer.seek(0)

        try:
            with zipfile.ZipFile(buffer, "r") as zf:
                # testzip() returns the name of the first bad file, or None if OK
                bad_file = zf.testzip()
                if bad_file is not None:
                    raise GtfsValidationError(
                        f"ZIP archive is corrupted: bad file '{bad_file}'"
                    )
        except zipfile.BadZipFile as e:
            raise GtfsValidationError(f"ZIP archive is corrupted: {e}")

        logger.info("ZIP integrity validation passed")

    def _extract_files(self, zip_bytes: bytes) -> dict[str, str]:
        """Extract target GTFS files from the ZIP archive.

        Validates that all mandatory files are present. Logs warnings for
        missing optional files and continues.

        Args:
            zip_bytes: Raw bytes of the validated ZIP file.

        Returns:
            Dictionary mapping filename to its decoded string content.

        Raises:
            GtfsValidationError: If any mandatory files are missing.
        """
        buffer = io.BytesIO(zip_bytes)
        contents: dict[str, str] = {}

        with zipfile.ZipFile(buffer, "r") as zf:
            available_files = set(zf.namelist())

            # Check mandatory files
            missing_mandatory = MANDATORY_FILES - available_files
            if missing_mandatory:
                sorted_missing = sorted(missing_mandatory)
                logger.error(
                    "Mandatory GTFS files missing from ZIP",
                    extra={"missing_files": sorted_missing},
                )
                raise GtfsValidationError(
                    f"Mandatory GTFS files missing: {sorted_missing}",
                    missing_files=sorted_missing,
                )

            # Check optional files
            missing_optional = OPTIONAL_FILES - available_files
            if missing_optional:
                logger.warning(
                    "Optional GTFS files missing from ZIP, continuing",
                    extra={"missing_files": sorted(missing_optional)},
                )

            # Extract all available target files
            for filename in ALL_TARGET_FILES:
                if filename in available_files:
                    raw_bytes = zf.read(filename)
                    contents[filename] = raw_bytes.decode("utf-8-sig")

        return contents
