"""Unit tests for RedisPublisher using a mock Redis client."""

from unittest.mock import AsyncMock, MagicMock, patch

import orjson
import pytest

from app.services.redis_publisher import RedisPublisher


@pytest.fixture
def mock_redis():
    """Create a mock async Redis client."""
    client = AsyncMock()
    # pipeline() is a synchronous method that returns an async-capable pipeline object
    pipeline = MagicMock()
    pipeline.set = MagicMock()
    pipeline.execute = AsyncMock()
    client.pipeline = MagicMock(return_value=pipeline)
    return client


@pytest.fixture
def publisher(mock_redis):
    """Create a RedisPublisher with mock Redis."""
    return RedisPublisher(mock_redis)


@pytest.mark.asyncio
async def test_publish_shape_sets_correct_key(publisher, mock_redis):
    """publish_shape should SET with key topology:{region}:{mode}:shape:{line_code}."""
    geojson = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[-43.17, -22.90], [-43.18, -22.91]]},
        "properties": {"line_code": "474", "mode": "BUS"},
    }

    await publisher.publish_shape("br-rj-rio", "BUS", "474", geojson)

    mock_redis.set.assert_called_once_with(
        "topology:br-rj-rio:BUS:shape:474",
        orjson.dumps(geojson),
    )


@pytest.mark.asyncio
async def test_publish_stops_sets_correct_key(publisher, mock_redis):
    """publish_stops should SET with key topology:{region}:{mode}:stops:{line_code}."""
    feature_collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-43.17, -22.90]},
                "properties": {"stop_name": "Central"},
            }
        ],
    }

    await publisher.publish_stops("br-rj-rio", "BRT", "52C", feature_collection)

    mock_redis.set.assert_called_once_with(
        "topology:br-rj-rio:BRT:stops:52C",
        orjson.dumps(feature_collection),
    )


@pytest.mark.asyncio
async def test_remove_key_calls_delete(publisher, mock_redis):
    """remove_key should DEL the specified key."""
    await publisher.remove_key("topology:br-rj-rio:BUS:shape:474")

    mock_redis.delete.assert_called_once_with("topology:br-rj-rio:BUS:shape:474")


@pytest.mark.asyncio
async def test_bulk_publish_uses_pipeline(publisher, mock_redis):
    """bulk_publish should use a Redis pipeline for batch SET operations."""
    entries = [
        ("topology:br-rj-rio:BUS:shape:474", {"type": "Feature", "geometry": {}}),
        ("topology:br-rj-rio:BUS:shape:485", {"type": "Feature", "geometry": {}}),
        ("topology:br-rj-rio:BRT:stops:52C", {"type": "FeatureCollection", "features": []}),
    ]

    await publisher.bulk_publish(entries)

    pipeline = mock_redis.pipeline.return_value
    assert pipeline.set.call_count == 3
    pipeline.set.assert_any_call(
        "topology:br-rj-rio:BUS:shape:474",
        orjson.dumps({"type": "Feature", "geometry": {}}),
    )
    pipeline.set.assert_any_call(
        "topology:br-rj-rio:BUS:shape:485",
        orjson.dumps({"type": "Feature", "geometry": {}}),
    )
    pipeline.set.assert_any_call(
        "topology:br-rj-rio:BRT:stops:52C",
        orjson.dumps({"type": "FeatureCollection", "features": []}),
    )
    pipeline.execute.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_publish_empty_entries_does_nothing(publisher, mock_redis):
    """bulk_publish with empty list should not create a pipeline."""
    await publisher.bulk_publish([])

    mock_redis.pipeline.assert_not_called()


@pytest.mark.asyncio
async def test_publish_shape_serializes_with_orjson(publisher, mock_redis):
    """publish_shape should serialize the geojson dict to bytes using orjson."""
    geojson = {"type": "Feature", "geometry": {"type": "LineString", "coordinates": []}}

    await publisher.publish_shape("sp-metro", "METRO", "L1", geojson)

    # Verify the value is bytes (orjson output)
    call_args = mock_redis.set.call_args
    key, value = call_args[0]
    assert isinstance(value, bytes)
    assert orjson.loads(value) == geojson


@pytest.mark.asyncio
async def test_publish_stops_serializes_with_orjson(publisher, mock_redis):
    """publish_stops should serialize the feature_collection dict to bytes using orjson."""
    fc = {"type": "FeatureCollection", "features": []}

    await publisher.publish_stops("sp-metro", "METRO", "L1", fc)

    call_args = mock_redis.set.call_args
    key, value = call_args[0]
    assert isinstance(value, bytes)
    assert orjson.loads(value) == fc


@pytest.mark.asyncio
async def test_publish_shape_no_ttl(publisher, mock_redis):
    """publish_shape should not set any TTL (no ex/px arguments)."""
    geojson = {"type": "Feature"}

    await publisher.publish_shape("br-rj-rio", "BUS", "100", geojson)

    # set() should be called with only key and value (no TTL kwargs)
    call_args = mock_redis.set.call_args
    assert call_args == ((
        "topology:br-rj-rio:BUS:shape:100",
        orjson.dumps(geojson),
    ),)


@pytest.mark.asyncio
async def test_publish_stops_no_ttl(publisher, mock_redis):
    """publish_stops should not set any TTL (no ex/px arguments)."""
    fc = {"type": "FeatureCollection", "features": []}

    await publisher.publish_stops("br-rj-rio", "BUS", "100", fc)

    call_args = mock_redis.set.call_args
    assert call_args == ((
        "topology:br-rj-rio:BUS:stops:100",
        orjson.dumps(fc),
    ),)
