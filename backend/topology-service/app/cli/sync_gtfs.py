"""Script CLI para sincronização manual ou agendada das fontes GTFS."""

import asyncio
import logging
import sys

from app.core.redis_client import redis_client
from app.services.gtfs_updater import GtfsUpdater


def setup_cli_logging():
    """Configura logs para o terminal com saída legível."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )


async def main():
    """Inicializa e roda o verificador de GTFS."""
    setup_cli_logging()
    logger = logging.getLogger("sync_gtfs")
    logger.info("Starting GTFS synchronization check via CLI...")

    try:
        await redis_client.connect()
        updater = GtfsUpdater()
        await updater.check_all_sources()
        logger.info("GTFS synchronization check completed.")
    except Exception as e:
        logger.error(f"GTFS synchronization failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        await redis_client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
