# UrbanRouter

UrbanRouter is an open-source collaborative urbanism platform. It allows users to create public transportation line proposals on an interactive map, justify their traces, and submit proposals for debate and voting. 

The system treats the transportation network through the lens of Graph Theory, where stations are "vertices" (nodes) with geographic coordinates (Lat/Lng), and the lines connecting them are "edges" with weights (distance/time) and transport modes (e.g., metro, bus, BRT).

## Architecture

The platform uses a decoupled and containerized microservices architecture:
- **Frontend:** Vite SPA (React), TypeScript, TailwindCSS v4.3, MapLibre GL JS (v5 via react-map-gl).
- **Backend:** Python (FastAPI), SQLAlchemy with GeoAlchemy2, Pydantic.
- **Database:** PostgreSQL with PostGIS extension for spatial queries.
- **Cache & Rate Limit:** Redis.
- **Gateway:** Nginx acting as a reverse proxy (handles WebSocket for Vite HMR).

## Getting Started

To run the project locally, you will need [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/).

1. **Clone the repository:**
   ```bash
   git clone https://github.com/TheCheepeer/UrbanRouter.git
   cd UrbanRouter
   ```

2. **Configure environment variables:**
   Copy the example environment file and adjust if necessary.
   ```bash
   cp .env.example .env
   # Add your MapTiler API Key (VITE_MAPTILER_KEY)
   # NOTE: Vite requires a copy of the .env file inside the `frontend/` directory.
   cp .env frontend/.env
   ```

3. **Start the Development Environment:**
   For local development with hot-reloading enabled, simply run:
   ```bash
   docker compose up -d --build
   ```
   This uses the default override (`docker-compose.override.yml`), mounting your local code inside the containers.
   - Frontend (Interactive Map): [http://localhost](http://localhost) (Proxied via Nginx to Vite on port `5173`)
   - Backend API Docs (Swagger UI): [http://localhost/api/docs](http://localhost/api/docs)
   - Database: Accessible locally at `localhost:5432`

4. **Start the Production Environment:**
   For production deployments without debug tools or hot-reloading, run:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
   - Frontend: [http://localhost](http://localhost) (built and served statically by Nginx)
   - Backend API: [http://localhost/api](http://localhost/api) (Swagger UI is disabled in production)

## Documentation

For more detailed information on specific parts of the project, please refer to the `docs/` directory:
- [Macro Architecture](docs/architecture.md)
- [Backend Documentation](docs/backend.md)
- [Frontend Documentation](docs/frontend.md)

## Contributing

We welcome contributions! Please see our [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on how to get started.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
