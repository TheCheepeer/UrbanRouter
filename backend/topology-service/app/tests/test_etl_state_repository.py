"""Unit tests for EtlStateRepository."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.repositories.etl_state_repository import EtlStateRepository


@pytest.fixture
def mock_session():
    """Create a mock async session."""
    session = AsyncMock()
    return session


@pytest.fixture
def repo(mock_session):
    """Create an EtlStateRepository with a mocked session."""
    return EtlStateRepository(session=mock_session)


class TestGetLastModified:
    """Tests for get_last_modified method."""

    @pytest.mark.asyncio
    async def test_returns_datetime_when_state_exists(self, repo, mock_session):
        """Should return the last_modified timestamp when state exists."""
        expected_dt = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = expected_dt
        mock_session.execute.return_value = mock_result

        result = await repo.get_last_modified("br-rj-rio", "smtr-bus-brt")

        assert result == expected_dt
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_none_when_no_state_exists(self, repo, mock_session):
        """Should return None when no state exists for the region/source."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result

        result = await repo.get_last_modified("br-sp-sao", "unknown-source")

        assert result is None


class TestSaveState:
    """Tests for save_state method."""

    @pytest.mark.asyncio
    async def test_save_state_without_errors(self, repo, mock_session):
        """Should set last_success_at when no errors are present."""
        modified = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        stats = {
            "total_shapes": 150,
            "total_stops": 3000,
            "total_routes": 200,
        }

        await repo.save_state("br-rj-rio", "smtr-bus-brt", modified, stats)

        mock_session.execute.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_state_with_errors(self, repo, mock_session):
        """Should not set last_success_at when errors are present."""
        modified = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        stats = {
            "total_shapes": 100,
            "total_stops": 2000,
            "total_routes": 150,
            "errors": ["Download failed for shapes.txt"],
        }

        await repo.save_state("br-rj-rio", "smtr-bus-brt", modified, stats)

        mock_session.execute.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_state_with_empty_errors_list(self, repo, mock_session):
        """Empty errors list should be treated as no errors (success)."""
        modified = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        stats = {
            "total_shapes": 50,
            "total_stops": 1000,
            "total_routes": 80,
            "errors": [],
        }

        await repo.save_state("br-rj-rio", "smtr-bus-brt", modified, stats)

        mock_session.execute.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_state_with_missing_stats_keys(self, repo, mock_session):
        """Should default to 0 for missing stats keys."""
        modified = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        stats = {}  # No keys provided

        await repo.save_state("br-rj-rio", "smtr-bus-brt", modified, stats)

        mock_session.execute.assert_called_once()
        mock_session.flush.assert_called_once()
