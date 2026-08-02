# Macro Architecture

UrbanRouter follows a containerized, microservices-oriented architecture using Docker Compose to orchestrate various services.

## System Components

### 1. Nginx Gateway
- **Role:** Reverse Proxy and API Gateway.
- **Function:** Routes incoming HTTP traffic to the appropriate container. 
  - `/` routes to the Frontend Next.js server on port 3000.
  - `/api/` routes to the Backend FastAPI server on port 8000.

### 2. Frontend (Next.js)
- **Role:** User Interface.
- **Stack:** Next.js (App Router), React, TypeScript, TailwindCSS.
- **Function:** Renders the interactive map (MapLibre GL JS) allowing users to visually click and create stations (vertices) and traces (edges).

### 3. Backend (FastAPI)
- **Role:** Core Business Logic and API.
- **Stack:** Python, FastAPI, SQLAlchemy, GeoAlchemy2, Pydantic, Alembic.
- **Function:** Handles CRUD operations for proposals, vertices, and edges. Enforces graph logic and provides the SSO Adapter interface for authentication.

### 4. Database (PostgreSQL + PostGIS)
- **Role:** Persistent Storage.
- **Function:** Stores relational data (Users, Proposals) and spatial data (Vertices, Edges). GeoAlchemy2 allows seamless integration of spatial data types (`Geometry('POINT')`, `Geometry('LINESTRING')`).

### 5. Cache & Messaging (Redis)
- **Role:** High-Speed Cache and Rate Limiting.
- **Function:** Optimizes spatial queries, caches frequently accessed map tiles or GeoJSON data, and handles request rate limiting to protect the backend.

## Graph Theory Integration
The platform maps public transport proposals to mathematical graphs:
- **Vertices (Nodes):** Represent transit stations. Each vertex has geographic coordinates.
- **Edges (Links):** Represent the path connecting two stations. Each edge has a modal type (e.g., bus, metro) and a weight (e.g., physical distance or travel time).
