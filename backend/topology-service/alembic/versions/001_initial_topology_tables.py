"""Initial topology tables.

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01 00:00:00.000000

Creates all 9 topology tables:
- topology_routes (partitioned by LIST region_id)
- topology_shapes (partitioned by LIST region_id)
- topology_stops (partitioned by LIST region_id)
- topology_connections (partitioned by LIST region_id)
- topology_route_stops (partitioned by LIST region_id)
- topology_calendar (partitioned by LIST region_id)
- topology_calendar_dates (partitioned by LIST region_id)
- topology_frequencies (partitioned by LIST region_id)
- etl_processing_state (NOT partitioned)

Enables extensions: postgis, pg_trgm
Creates trigram indexes for search and spatial indexes on geom columns.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # Enable required PostgreSQL extensions
    # ------------------------------------------------------------------
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

    # ------------------------------------------------------------------
    # 1. topology_routes — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_routes (
            route_id VARCHAR NOT NULL,
            region_id VARCHAR NOT NULL,
            line_code VARCHAR,
            route_long_name VARCHAR,
            route_color VARCHAR,
            route_type INTEGER,
            mode VARCHAR,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (route_id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_routes
    op.execute("""
        CREATE INDEX idx_routes_line_code ON topology_routes (line_code);
    """)
    op.execute("""
        CREATE INDEX idx_routes_mode ON topology_routes (mode);
    """)
    op.execute("""
        CREATE INDEX idx_routes_source_id ON topology_routes (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_routes_is_active ON topology_routes (is_active);
    """)

    # ------------------------------------------------------------------
    # 2. topology_shapes — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_shapes (
            shape_id VARCHAR NOT NULL,
            region_id VARCHAR NOT NULL,
            route_id VARCHAR,
            line_code VARCHAR,
            mode VARCHAR,
            source_id VARCHAR,
            geom geometry(LineString, 4326),
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (shape_id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_shapes
    op.execute("""
        CREATE INDEX idx_shapes_route_id ON topology_shapes (route_id);
    """)
    op.execute("""
        CREATE INDEX idx_shapes_line_code ON topology_shapes (line_code);
    """)
    op.execute("""
        CREATE INDEX idx_shapes_mode ON topology_shapes (mode);
    """)
    op.execute("""
        CREATE INDEX idx_shapes_source_id ON topology_shapes (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_shapes_is_active ON topology_shapes (is_active);
    """)

    # ------------------------------------------------------------------
    # 3. topology_stops — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_stops (
            stop_id VARCHAR NOT NULL,
            region_id VARCHAR NOT NULL,
            stop_name VARCHAR,
            geom geometry(Point, 4326),
            location_type INTEGER DEFAULT 0,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (stop_id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_stops
    op.execute("""
        CREATE INDEX idx_stops_stop_name ON topology_stops (stop_name);
    """)
    op.execute("""
        CREATE INDEX idx_stops_source_id ON topology_stops (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_stops_is_active ON topology_stops (is_active);
    """)

    # ------------------------------------------------------------------
    # 4. topology_connections — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_connections (
            id SERIAL,
            from_stop_id VARCHAR,
            to_stop_id VARCHAR,
            route_id VARCHAR,
            shape_id VARCHAR,
            mode VARCHAR,
            region_id VARCHAR NOT NULL,
            sequence_order INTEGER,
            distance_meters DOUBLE PRECISION,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_connections
    op.execute("""
        CREATE INDEX idx_connections_route_id ON topology_connections (route_id);
    """)
    op.execute("""
        CREATE INDEX idx_connections_mode ON topology_connections (mode);
    """)
    op.execute("""
        CREATE INDEX idx_connections_source_id ON topology_connections (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_connections_is_active ON topology_connections (is_active);
    """)

    # ------------------------------------------------------------------
    # 5. topology_route_stops — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_route_stops (
            id SERIAL,
            route_id VARCHAR,
            stop_id VARCHAR,
            line_code VARCHAR,
            mode VARCHAR,
            region_id VARCHAR NOT NULL,
            stop_sequence INTEGER,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_route_stops
    op.execute("""
        CREATE INDEX idx_route_stops_route_id ON topology_route_stops (route_id);
    """)
    op.execute("""
        CREATE INDEX idx_route_stops_stop_id ON topology_route_stops (stop_id);
    """)
    op.execute("""
        CREATE INDEX idx_route_stops_line_code ON topology_route_stops (line_code);
    """)
    op.execute("""
        CREATE INDEX idx_route_stops_mode ON topology_route_stops (mode);
    """)
    op.execute("""
        CREATE INDEX idx_route_stops_source_id ON topology_route_stops (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_route_stops_is_active ON topology_route_stops (is_active);
    """)

    # ------------------------------------------------------------------
    # 6. topology_calendar — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_calendar (
            service_id VARCHAR NOT NULL,
            region_id VARCHAR NOT NULL,
            monday BOOLEAN,
            tuesday BOOLEAN,
            wednesday BOOLEAN,
            thursday BOOLEAN,
            friday BOOLEAN,
            saturday BOOLEAN,
            sunday BOOLEAN,
            start_date DATE,
            end_date DATE,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (service_id, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_calendar
    op.execute("""
        CREATE INDEX idx_calendar_source_id ON topology_calendar (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_calendar_is_active ON topology_calendar (is_active);
    """)

    # ------------------------------------------------------------------
    # 7. topology_calendar_dates — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_calendar_dates (
            service_id VARCHAR NOT NULL,
            date DATE NOT NULL,
            region_id VARCHAR NOT NULL,
            exception_type INTEGER,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (service_id, date, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_calendar_dates
    op.execute("""
        CREATE INDEX idx_calendar_dates_source_id ON topology_calendar_dates (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_calendar_dates_is_active ON topology_calendar_dates (is_active);
    """)

    # ------------------------------------------------------------------
    # 8. topology_frequencies — partitioned by LIST (region_id)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE topology_frequencies (
            trip_id VARCHAR NOT NULL,
            start_time VARCHAR NOT NULL,
            region_id VARCHAR NOT NULL,
            end_time VARCHAR,
            headway_secs INTEGER,
            exact_times INTEGER DEFAULT 0,
            source_id VARCHAR,
            is_active BOOLEAN DEFAULT true,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (trip_id, start_time, region_id)
        ) PARTITION BY LIST (region_id);
    """)

    # Indexes on topology_frequencies
    op.execute("""
        CREATE INDEX idx_frequencies_source_id ON topology_frequencies (source_id);
    """)
    op.execute("""
        CREATE INDEX idx_frequencies_is_active ON topology_frequencies (is_active);
    """)

    # ------------------------------------------------------------------
    # 9. etl_processing_state — NOT partitioned
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TABLE etl_processing_state (
            region_id VARCHAR NOT NULL,
            source_id VARCHAR NOT NULL,
            last_modified TIMESTAMPTZ,
            last_run_at TIMESTAMPTZ,
            last_success_at TIMESTAMPTZ,
            total_shapes INTEGER DEFAULT 0,
            total_stops INTEGER DEFAULT 0,
            total_routes INTEGER DEFAULT 0,
            errors JSONB,
            updated_at TIMESTAMPTZ DEFAULT now(),
            PRIMARY KEY (region_id, source_id)
        );
    """)

    # ------------------------------------------------------------------
    # Trigram indexes for text search (pg_trgm)
    # ------------------------------------------------------------------
    op.execute("""
        CREATE INDEX idx_routes_line_code_trgm
        ON topology_routes USING gin (line_code gin_trgm_ops)
        WHERE is_active = true;
    """)
    op.execute("""
        CREATE INDEX idx_routes_long_name_trgm
        ON topology_routes USING gin (route_long_name gin_trgm_ops)
        WHERE is_active = true;
    """)
    op.execute("""
        CREATE INDEX idx_stops_name_trgm
        ON topology_stops USING gin (stop_name gin_trgm_ops)
        WHERE is_active = true;
    """)

    # ------------------------------------------------------------------
    # Spatial indexes (GiST) on geometry columns
    # ------------------------------------------------------------------
    op.execute("""
        CREATE INDEX idx_shapes_geom
        ON topology_shapes USING gist (geom);
    """)
    op.execute("""
        CREATE INDEX idx_stops_geom
        ON topology_stops USING gist (geom);
    """)


def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.execute("DROP TABLE IF EXISTS etl_processing_state CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_frequencies CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_calendar_dates CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_calendar CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_route_stops CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_connections CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_stops CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_shapes CASCADE;")
    op.execute("DROP TABLE IF EXISTS topology_routes CASCADE;")

    # Note: Extensions are not dropped as they may be used by other services
