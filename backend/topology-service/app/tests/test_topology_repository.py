"""Unit tests for TopologyRepository soft-delete and lifecycle methods."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.repositories.topology_repository import TopologyRepository


@pytest.fixture
def mock_session():
    """Create a mock async session."""
    session = AsyncMock()
    return session


@pytest.fixture
def repo(mock_session):
    """Create a TopologyRepository with a mocked session."""
    return TopologyRepository(session=mock_session)


class TestSoftDeleteStale:
    """Tests for soft_delete_stale method."""

    @pytest.mark.asyncio
    async def test_soft_delete_stale_returns_counts_per_table(self, repo, mock_session):
        """soft_delete_stale should return a dict with counts for each table."""
        # Mock execute to return a result with rowcount
        mock_result = MagicMock()
        mock_result.rowcount = 3
        mock_session.execute.return_value = mock_result

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        counts = await repo.soft_delete_stale(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        # Should have entries for all 8 topology tables
        assert len(counts) == 8
        assert "topology_shapes" in counts
        assert "topology_stops" in counts
        assert "topology_routes" in counts
        assert "topology_connections" in counts
        assert "topology_route_stops" in counts
        assert "topology_calendar" in counts
        assert "topology_calendar_dates" in counts
        assert "topology_frequencies" in counts

        # Each table should report 3 deactivated records
        for table_name, count in counts.items():
            assert count == 3

    @pytest.mark.asyncio
    async def test_soft_delete_stale_calls_execute_for_each_table(
        self, repo, mock_session
    ):
        """soft_delete_stale should execute an UPDATE for each topology table."""
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_session.execute.return_value = mock_result

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        await repo.soft_delete_stale(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        # 8 tables = 8 execute calls
        assert mock_session.execute.call_count == 8
        # flush should be called once at the end
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_soft_delete_stale_zero_counts_when_nothing_stale(
        self, repo, mock_session
    ):
        """When no records are stale, all counts should be 0."""
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_session.execute.return_value = mock_result

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        counts = await repo.soft_delete_stale(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        for count in counts.values():
            assert count == 0


class TestGetInactiveKeys:
    """Tests for get_inactive_keys method."""

    @pytest.mark.asyncio
    async def test_get_inactive_keys_returns_shape_keys(self, repo, mock_session):
        """Should return Redis keys for deactivated shapes."""
        # First call returns shapes, second call returns empty route_stops
        shape_rows = [MagicMock(mode="BUS", line_code="474")]
        route_stop_rows = []

        mock_session.execute.side_effect = [
            MagicMock(__iter__=lambda self: iter(shape_rows)),
            MagicMock(__iter__=lambda self: iter(route_stop_rows)),
        ]

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        keys = await repo.get_inactive_keys(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        assert "topology:br-rj-rio:BUS:shape:474" in keys

    @pytest.mark.asyncio
    async def test_get_inactive_keys_returns_stop_keys(self, repo, mock_session):
        """Should return Redis keys for deactivated route_stops."""
        shape_rows = []
        route_stop_rows = [MagicMock(mode="BRT", line_code="52C")]

        mock_session.execute.side_effect = [
            MagicMock(__iter__=lambda self: iter(shape_rows)),
            MagicMock(__iter__=lambda self: iter(route_stop_rows)),
        ]

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        keys = await repo.get_inactive_keys(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        assert "topology:br-rj-rio:BRT:stops:52C" in keys

    @pytest.mark.asyncio
    async def test_get_inactive_keys_combines_shape_and_stop_keys(
        self, repo, mock_session
    ):
        """Should return both shape and stop keys."""
        shape_rows = [
            MagicMock(mode="BUS", line_code="474"),
            MagicMock(mode="BRT", line_code="52C"),
        ]
        route_stop_rows = [
            MagicMock(mode="BUS", line_code="474"),
        ]

        mock_session.execute.side_effect = [
            MagicMock(__iter__=lambda self: iter(shape_rows)),
            MagicMock(__iter__=lambda self: iter(route_stop_rows)),
        ]

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        keys = await repo.get_inactive_keys(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        assert len(keys) == 3
        assert "topology:br-rj-rio:BUS:shape:474" in keys
        assert "topology:br-rj-rio:BRT:shape:52C" in keys
        assert "topology:br-rj-rio:BUS:stops:474" in keys

    @pytest.mark.asyncio
    async def test_get_inactive_keys_skips_null_mode_or_line_code(
        self, repo, mock_session
    ):
        """Should skip entries where mode or line_code is None."""
        shape_rows = [
            MagicMock(mode=None, line_code="474"),
            MagicMock(mode="BUS", line_code=None),
            MagicMock(mode="BUS", line_code="100"),
        ]
        route_stop_rows = []

        mock_session.execute.side_effect = [
            MagicMock(__iter__=lambda self: iter(shape_rows)),
            MagicMock(__iter__=lambda self: iter(route_stop_rows)),
        ]

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        keys = await repo.get_inactive_keys(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        assert len(keys) == 1
        assert "topology:br-rj-rio:BUS:shape:100" in keys

    @pytest.mark.asyncio
    async def test_get_inactive_keys_empty_when_nothing_deactivated(
        self, repo, mock_session
    ):
        """Should return empty list when no records are deactivated."""
        mock_session.execute.side_effect = [
            MagicMock(__iter__=lambda self: iter([])),
            MagicMock(__iter__=lambda self: iter([])),
        ]

        cycle_start = datetime(2024, 1, 15, 12, 0, 0)
        keys = await repo.get_inactive_keys(
            region_id="br-rj-rio",
            source_id="smtr-bus-brt",
            cycle_start=cycle_start,
        )

        assert keys == []


class TestHardDeleteInactive:
    """Tests for hard_delete_inactive method."""

    @pytest.mark.asyncio
    async def test_hard_delete_inactive_returns_total_count(self, repo, mock_session):
        """Should return total count of deleted records across all tables."""
        mock_result = MagicMock()
        mock_result.rowcount = 5
        mock_session.execute.return_value = mock_result

        total = await repo.hard_delete_inactive(older_than_days=90)

        # 8 tables × 5 records each = 40
        assert total == 40

    @pytest.mark.asyncio
    async def test_hard_delete_inactive_default_90_days(self, repo, mock_session):
        """Default older_than_days should be 90."""
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_session.execute.return_value = mock_result

        total = await repo.hard_delete_inactive()

        assert total == 0
        # Should have executed 8 DELETE statements
        assert mock_session.execute.call_count == 8
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_hard_delete_inactive_zero_when_nothing_to_delete(
        self, repo, mock_session
    ):
        """Should return 0 when no inactive records are old enough."""
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_session.execute.return_value = mock_result

        total = await repo.hard_delete_inactive(older_than_days=30)

        assert total == 0

    @pytest.mark.asyncio
    async def test_hard_delete_inactive_custom_days(self, repo, mock_session):
        """Should accept custom older_than_days parameter."""
        mock_result = MagicMock()
        mock_result.rowcount = 2
        mock_session.execute.return_value = mock_result

        total = await repo.hard_delete_inactive(older_than_days=7)

        # 8 tables × 2 records each = 16
        assert total == 16
