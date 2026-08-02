# UrbanRouter

UrbanRouter is an open-source collaborative urbanism platform. It allows users to create public transportation line proposals on an interactive map, justify their traces, and submit proposals for debate and voting. 

The system treats the transportation network through the lens of Graph Theory, where stations are "vertices" (nodes) with geographic coordinates (Lat/Lng), and the lines connecting them are "edges" with weights (distance/time) and transport modes (e.g., metro, bus, BRT).

## Architecture

The platform uses a decoupled and containerized microservices architecture:
- **Frontend:** Next.js (React), TypeScript, TailwindCSS, MapLibre GL JS (via react-map-gl).
- **Backend:** Python (FastAPI), SQLAlchemy with GeoAlchemy2, Pydantic.
- **Database:** PostgreSQL with PostGIS extension for spatial queries.
- **Cache & Rate Limit:** Redis.
- **Gateway:** Nginx acting as a reverse proxy.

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
   ```

3. **Start the containers:**
   ```bash
   docker compose up -d --build
   ```

4. **Access the application:**
   - Frontend (Interactive Map): [http://localhost](http://localhost)
   - Backend API Docs (Swagger UI): [http://localhost/api/docs](http://localhost/api/docs)

## Documentation

For more detailed information on specific parts of the project, please refer to the `docs/` directory:
- [Macro Architecture](docs/architecture.md)
- [Backend Documentation](docs/backend.md)
- [Frontend Documentation](docs/frontend.md)

## Contributing

We welcome contributions! Please see our [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on how to get started.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
