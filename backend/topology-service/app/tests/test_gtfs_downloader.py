"""Unit tests for GtfsDownloader."""

import io
import zipfile

import httpx
import pytest

from app.services.gtfs_downloader import (
    ALL_TARGET_FILES,
    MANDATORY_FILES,
    OPTIONAL_FILES,
    GtfsDownloadError,
    GtfsDownloader,
    GtfsValidationError,
)


def _create_zip(files: dict[str, str]) -> bytes:
    """Helper to create a ZIP archive in memory with given files."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buffer.getvalue()


def _make_full_gtfs_zip() -> bytes:
    """Create a valid GTFS ZIP with all mandatory and optional files."""
    files = {
        "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\nS1,-22.9,-43.1,1\n",
        "routes.txt": "route_id,route_short_name,route_long_name,route_type\nR1,474,Test,700\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nST1,Central,-22.9,-43.1\n",
        "trips.txt": "trip_id,route_id,service_id\nT1,R1,SV1\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:01:00,ST1,1\n",
        "frequencies.txt": "trip_id,start_time,end_time,headway_secs\nT1,06:00:00,22:00:00,600\n",
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nSV1,1,1,1,1,1,0,0,20240101,20241231\n",
        "calendar_dates.txt": "service_id,date,exception_type\nSV1,20240325,1\n",
    }
    return _create_zip(files)


def _make_mandatory_only_zip() -> bytes:
    """Create a GTFS ZIP with only mandatory files."""
    files = {
        "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\nS1,-22.9,-43.1,1\n",
        "routes.txt": "route_id,route_short_name,route_long_name,route_type\nR1,474,Test,700\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nST1,Central,-22.9,-43.1\n",
        "trips.txt": "trip_id,route_id,service_id\nT1,R1,SV1\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:01:00,ST1,1\n",
    }
    return _create_zip(files)


class TestZipValidation:
    """Tests for ZIP validation logic."""

    def test_valid_zip_passes(self):
        downloader = GtfsDownloader()
        zip_bytes = _make_full_gtfs_zip()
        # Should not raise
        downloader._validate_zip(zip_bytes)

    def test_empty_bytes_raises(self):
        downloader = GtfsDownloader()
        with pytest.raises(GtfsValidationError, match="empty"):
            downloader._validate_zip(b"")

    def test_not_a_zip_raises(self):
        downloader = GtfsDownloader()
        with pytest.raises(GtfsValidationError, match="not a valid ZIP"):
            downloader._validate_zip(b"this is not a zip file at all")

    def test_corrupted_zip_raises(self):
        downloader = GtfsDownloader()
        # Create a valid zip then corrupt it
        valid_zip = _make_full_gtfs_zip()
        # Corrupt the middle of the file
        corrupted = valid_zip[:50] + b"\x00" * 100 + valid_zip[150:]
        with pytest.raises(GtfsValidationError):
            downloader._validate_zip(corrupted)


class TestFileExtraction:
    """Tests for file extraction logic."""

    def test_extracts_all_files(self):
        downloader = GtfsDownloader()
        zip_bytes = _make_full_gtfs_zip()
        contents = downloader._extract_files(zip_bytes)

        assert set(contents.keys()) == ALL_TARGET_FILES
        assert "S1" in contents["shapes.txt"]
        assert "R1" in contents["routes.txt"]
        assert "ST1" in contents["stops.txt"]
        assert "T1" in contents["trips.txt"]
        assert "08:00:00" in contents["stop_times.txt"]
        assert "600" in contents["frequencies.txt"]
        assert "SV1" in contents["calendar.txt"]
        assert "20240325" in contents["calendar_dates.txt"]

    def test_mandatory_only_zip_succeeds(self, caplog):
        """ZIP with only mandatory files should succeed with warnings."""
        import logging

        downloader = GtfsDownloader()
        zip_bytes = _make_mandatory_only_zip()

        with caplog.at_level(logging.WARNING):
            contents = downloader._extract_files(zip_bytes)

        assert set(contents.keys()) == MANDATORY_FILES
        assert "Optional GTFS files missing" in caplog.text

    def test_missing_mandatory_file_raises(self):
        """ZIP missing a mandatory file should raise with details."""
        # Create ZIP without shapes.txt
        files = {
            "routes.txt": "route_id,route_short_name,route_long_name,route_type\nR1,474,Test,700\n",
            "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nST1,Central,-22.9,-43.1\n",
            "trips.txt": "trip_id,route_id,service_id\nT1,R1,SV1\n",
            "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:01:00,ST1,1\n",
        }
        zip_bytes = _create_zip(files)
        downloader = GtfsDownloader()

        with pytest.raises(GtfsValidationError) as exc_info:
            downloader._extract_files(zip_bytes)

        assert "shapes.txt" in exc_info.value.missing_files

    def test_missing_multiple_mandatory_files_raises(self):
        """ZIP missing multiple mandatory files should list all of them."""
        files = {
            "routes.txt": "route_id,route_short_name,route_long_name,route_type\nR1,474,Test,700\n",
            "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nST1,Central,-22.9,-43.1\n",
        }
        zip_bytes = _create_zip(files)
        downloader = GtfsDownloader()

        with pytest.raises(GtfsValidationError) as exc_info:
            downloader._extract_files(zip_bytes)

        missing = exc_info.value.missing_files
        assert "shapes.txt" in missing
        assert "trips.txt" in missing
        assert "stop_times.txt" in missing

    def test_utf8_bom_handled(self):
        """Files with UTF-8 BOM should be decoded correctly."""
        files = {
            "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\nS1,-22.9,-43.1,1\n",
            "routes.txt": "route_id,route_short_name,route_long_name,route_type\nR1,474,Test,700\n",
            "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nST1,Central,-22.9,-43.1\n",
            "trips.txt": "trip_id,route_id,service_id\nT1,R1,SV1\n",
            "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:01:00,ST1,1\n",
        }
        # Write with BOM bytes (utf-8-sig encoding adds BOM prefix)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            for name, content in files.items():
                zf.writestr(name, content.encode("utf-8-sig"))
        zip_bytes = buffer.getvalue()

        downloader = GtfsDownloader()
        contents = downloader._extract_files(zip_bytes)

        # BOM should be stripped by utf-8-sig decoding
        assert not contents["shapes.txt"].startswith("\ufeff")
        assert contents["shapes.txt"].startswith("shape_id")


class TestDownloadWithRetries:
    """Tests for download with retry logic."""

    pytestmark = pytest.mark.asyncio

    async def test_successful_download_first_attempt(self):
        """Successful download on first attempt."""
        zip_bytes = _make_full_gtfs_zip()

        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, content=zip_bytes)
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        result = await downloader._download_with_retries("https://example.com/gtfs.zip")
        assert result == zip_bytes

    async def test_retries_on_http_error(self):
        """Should retry on HTTP errors and succeed on later attempt."""
        zip_bytes = _make_full_gtfs_zip()
        attempt_count = {"value": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            attempt_count["value"] += 1
            if attempt_count["value"] < 3:
                return httpx.Response(500, text="Server Error")
            return httpx.Response(200, content=zip_bytes)

        transport = httpx.MockTransport(handler)
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        result = await downloader._download_with_retries("https://example.com/gtfs.zip")
        assert result == zip_bytes
        assert attempt_count["value"] == 3

    async def test_raises_after_max_retries(self):
        """Should raise GtfsDownloadError after exhausting retries."""
        transport = httpx.MockTransport(
            lambda request: httpx.Response(500, text="Server Error")
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        with pytest.raises(GtfsDownloadError, match="failed after 3 attempts"):
            await downloader._download_with_retries("https://example.com/gtfs.zip")

    async def test_retries_on_network_error(self):
        """Should retry on network errors."""
        attempt_count = {"value": 0}
        zip_bytes = _make_full_gtfs_zip()

        def handler(request: httpx.Request) -> httpx.Response:
            attempt_count["value"] += 1
            if attempt_count["value"] < 2:
                raise httpx.ConnectError("Connection refused")
            return httpx.Response(200, content=zip_bytes)

        transport = httpx.MockTransport(handler)
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        result = await downloader._download_with_retries("https://example.com/gtfs.zip")
        assert result == zip_bytes
        assert attempt_count["value"] == 2


class TestDownloadAndExtract:
    """Integration tests for the full download_and_extract flow."""

    pytestmark = pytest.mark.asyncio

    async def test_full_flow_success(self):
        """Full download → validate → extract flow."""
        zip_bytes = _make_full_gtfs_zip()

        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, content=zip_bytes)
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        contents = await downloader.download_and_extract("https://example.com/gtfs.zip")

        assert set(contents.keys()) == ALL_TARGET_FILES
        assert "S1" in contents["shapes.txt"]

    async def test_full_flow_download_failure(self):
        """Full flow raises on download failure."""
        transport = httpx.MockTransport(
            lambda request: httpx.Response(503, text="Unavailable")
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        with pytest.raises(GtfsDownloadError):
            await downloader.download_and_extract("https://example.com/gtfs.zip")

    async def test_full_flow_invalid_zip(self):
        """Full flow raises on invalid ZIP content."""
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, content=b"not a zip")
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        with pytest.raises(GtfsValidationError, match="not a valid ZIP"):
            await downloader.download_and_extract("https://example.com/gtfs.zip")

    async def test_full_flow_missing_mandatory(self):
        """Full flow raises when mandatory files are missing."""
        # ZIP with only routes.txt
        files = {"routes.txt": "route_id,route_short_name\nR1,474\n"}
        zip_bytes = _create_zip(files)

        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, content=zip_bytes)
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        with pytest.raises(GtfsValidationError) as exc_info:
            await downloader.download_and_extract("https://example.com/gtfs.zip")

        assert len(exc_info.value.missing_files) == 4  # missing 4 of 5 mandatory

    async def test_returns_dict_str_str(self):
        """Return type is dict[str, str] with decoded content."""
        zip_bytes = _make_full_gtfs_zip()

        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, content=zip_bytes)
        )
        client = httpx.AsyncClient(transport=transport)
        downloader = GtfsDownloader(client=client)

        contents = await downloader.download_and_extract("https://example.com/gtfs.zip")

        for filename, content in contents.items():
            assert isinstance(filename, str)
            assert isinstance(content, str)
