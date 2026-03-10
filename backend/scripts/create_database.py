import asyncio
import os
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
import asyncpg

async def main():
    load_dotenv()
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise RuntimeError("DATABASE_URL not set")
    url = make_url(db_url)
    target_db = url.database
    admin_url = url.set(database="postgres").set(drivername="postgresql")
    dsn = admin_url.render_as_string(hide_password=False)
    conn = await asyncpg.connect(dsn)
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname=$1", target_db)
        if not exists:
            owner = url.username or "postgres"
            await conn.execute(f'CREATE DATABASE "{target_db}" OWNER "{owner}"')
            print(f'Created database "{target_db}"')
        else:
            print(f'Database "{target_db}" already exists')
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(main())
