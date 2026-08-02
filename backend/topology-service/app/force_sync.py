import asyncio
from app.services.etl_pipeline import EtlPipeline
from app.schemas.config import load_gtfs_sources
from app.core.redis_client import redis_client
from datetime import datetime, UTC

async def force_sync():
    print("Connecting to Redis...")
    await redis_client.connect()
    try:
        print("Forcing GTFS Sync...")
        sources = load_gtfs_sources()
        for region_id, source in sources:
            print(f"Syncing {region_id} / {source.id}...")
            pipeline = EtlPipeline()
            await pipeline.run(region_id, source, modified_remote=datetime.now(UTC))
        print("Done!")
    finally:
        await redis_client.disconnect()

if __name__ == "__main__":
    asyncio.run(force_sync())
