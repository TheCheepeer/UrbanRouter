"""Tests for the providers.json configuration loader and GtfsSourceConfig schema."""

import json
import tempfile
from pathlib import Path

import pytest

from app.schemas.config import GtfsSourceConfig, load_gtfs_sources


class TestGtfsSourceConfig:
    """Tests for the GtfsSourceConfig Pydantic model."""

    def test_valid_source_config(self):
        """A valid source config should parse correctly."""
        config = GtfsSourceConfig(
            id="gtfs-rio-sppo",
            item_id="abc123",
            detection_url="https://example.com/{item_id}/metadata",
            download_url="https://example.com/{item_id}/download",
            route_type_mapping={"700": "BUS", "702": "BRT"},
        )
        assert config.id == "gtfs-rio-sppo"
        assert config.item_id == "abc123"
        assert config.route_type_mapping == {"700": "BUS", "702": "BRT"}

    def test_resolved_detection_url(self):
        """resolved_detection_url should replace {item_id} with actual value."""
        config = GtfsSourceConfig(
            id="test",
            item_id="my-item-123",
            detection_url="https://api.example.com/{item_id}/info",
            download_url="https://api.example.com/{item_id}/zip",
            route_type_mapping={"700": "BUS"},
        )
        assert config.resolved_detection_url == "https://api.example.com/my-item-123/info"

    def test_resolved_download_url(self):
        """resolved_download_url should replace {item_id} with actual value."""
        config = GtfsSourceConfig(
            id="test",
            item_id="xyz-456",
            detection_url="https://api.example.com/{item_id}/info",
            download_url="https://cdn.example.com/{item_id}/gtfs.zip",
            route_type_mapping={"3": "BUS"},
        )
        assert config.resolved_download_url == "https://cdn.example.com/xyz-456/gtfs.zip"

    def test_empty_route_type_mapping_raises(self):
        """An empty route_type_mapping should raise a validation error."""
        with pytest.raises(Exception):
            GtfsSourceConfig(
                id="test",
                item_id="abc",
                detection_url="https://example.com/{item_id}",
                download_url="https://example.com/{item_id}",
                route_type_mapping={},
            )

    def test_missing_required_fields_raises(self):
        """Missing required fields should raise a validation error."""
        with pytest.raises(Exception):
            GtfsSourceConfig(
                id="test",
                item_id="abc",
                detection_url="https://example.com/{item_id}",
                # missing download_url and route_type_mapping
            )


class TestLoadGtfsSources:
    """Tests for the load_gtfs_sources config loader function."""

    def _write_providers(self, data: dict) -> str:
        """Write a providers.json to a temp file and return the path."""
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        json.dump(data, tmp)
        tmp.close()
        return tmp.name

    def test_loads_valid_sources(self):
        """Should load valid GTFS sources from nodes with gtfs_sources field."""
        providers = {
            "nodes": {
                "br-rj-rio": {
                    "id": "br-rj-rio",
                    "display_name": "Rio de Janeiro",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-rio",
                            "item_id": "item123",
                            "detection_url": "https://api.example.com/{item_id}/meta",
                            "download_url": "https://api.example.com/{item_id}/zip",
                            "route_type_mapping": {"700": "BUS"},
                        }
                    ],
                }
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 1
        region_id, source = result[0]
        assert region_id == "br-rj-rio"
        assert source.id == "gtfs-rio"
        assert source.item_id == "item123"
        assert source.resolved_detection_url == "https://api.example.com/item123/meta"

    def test_ignores_nodes_without_gtfs_sources(self):
        """Nodes without gtfs_sources field should be ignored."""
        providers = {
            "nodes": {
                "world": {
                    "id": "world",
                    "display_name": "World",
                    "type": "ROOT",
                },
                "br-rj-rio": {
                    "id": "br-rj-rio",
                    "display_name": "Rio",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-rio",
                            "item_id": "item123",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {"700": "BUS"},
                        }
                    ],
                },
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 1
        assert result[0][0] == "br-rj-rio"

    def test_skips_sources_without_route_type_mapping(self):
        """Sources without route_type_mapping should be skipped with error log."""
        providers = {
            "nodes": {
                "br-rj-rio": {
                    "id": "br-rj-rio",
                    "display_name": "Rio",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-valid",
                            "item_id": "item1",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {"700": "BUS"},
                        },
                        {
                            "id": "gtfs-invalid",
                            "item_id": "item2",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {},
                        },
                    ],
                }
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 1
        assert result[0][1].id == "gtfs-valid"

    def test_skips_sources_with_missing_route_type_mapping(self):
        """Sources with missing route_type_mapping key should be skipped."""
        providers = {
            "nodes": {
                "br-rj-rio": {
                    "id": "br-rj-rio",
                    "display_name": "Rio",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-no-mapping",
                            "item_id": "item1",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                        },
                    ],
                }
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 0

    def test_multiple_regions_multiple_sources(self):
        """Should load sources from multiple regions."""
        providers = {
            "nodes": {
                "br-rj-rio": {
                    "id": "br-rj-rio",
                    "display_name": "Rio",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-rio-bus",
                            "item_id": "item1",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {"700": "BUS"},
                        },
                        {
                            "id": "gtfs-rio-brt",
                            "item_id": "item2",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {"702": "BRT"},
                        },
                    ],
                },
                "br-sp-spo": {
                    "id": "br-sp-spo",
                    "display_name": "São Paulo",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "gtfs-sp",
                            "item_id": "item3",
                            "detection_url": "https://example.com/{item_id}",
                            "download_url": "https://example.com/{item_id}",
                            "route_type_mapping": {"3": "BUS"},
                        }
                    ],
                },
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 3
        region_ids = [r[0] for r in result]
        assert "br-rj-rio" in region_ids
        assert "br-sp-spo" in region_ids

    def test_nonexistent_file_returns_empty(self):
        """A nonexistent config file should return empty list."""
        result = load_gtfs_sources(config_path="/nonexistent/path/providers.json")
        assert result == []

    def test_invalid_json_returns_empty(self):
        """An invalid JSON file should return empty list."""
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        tmp.write("not valid json {{{")
        tmp.close()
        result = load_gtfs_sources(config_path=tmp.name)
        assert result == []

    def test_empty_nodes_returns_empty(self):
        """A providers.json with no nodes should return empty list."""
        providers = {"nodes": {}}
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)
        assert result == []

    def test_uses_node_id_as_region_id(self):
        """Should use the node's 'id' field as region_id."""
        providers = {
            "nodes": {
                "some-key": {
                    "id": "actual-region-id",
                    "display_name": "Test",
                    "type": "CITY",
                    "gtfs_sources": [
                        {
                            "id": "src",
                            "item_id": "x",
                            "detection_url": "https://a.com/{item_id}",
                            "download_url": "https://a.com/{item_id}",
                            "route_type_mapping": {"1": "BUS"},
                        }
                    ],
                }
            }
        }
        path = self._write_providers(providers)
        result = load_gtfs_sources(config_path=path)

        assert len(result) == 1
        assert result[0][0] == "actual-region-id"
