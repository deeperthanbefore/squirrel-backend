import asyncio
import sys
from pathlib import Path
from sqlalchemy import text
from passlib.context import CryptContext

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import async_engine

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def migrate():
    print("Starting migration...")
    async with async_engine.begin() as conn:
        # 1. Rename columns
        try:
            # Check if username column already exists to avoid double migration
            # This is a simple check; for production, use Alembic
            await conn.execute(text("ALTER TABLE admins RENAME COLUMN wallet_address TO username"))
            print("Renamed wallet_address to username")
        except Exception as e:
            if "undefined column" in str(e).lower() or "does not exist" in str(e).lower():
                print("Column wallet_address might not exist (already migrated?)")
            else:
                print(f"Note on renaming wallet_address: {e}")

        try:
            await conn.execute(text("ALTER TABLE admins RENAME COLUMN nonce TO password"))
            print("Renamed nonce to password")
        except Exception as e:
            if "undefined column" in str(e).lower() or "does not exist" in str(e).lower():
                print("Column nonce might not exist (already migrated?)")
            else:
                print(f"Note on renaming nonce: {e}")

        # 2. Alter column types
        try:
            await conn.execute(text("ALTER TABLE admins ALTER COLUMN username TYPE VARCHAR(64)"))
            print("Altered username type to VARCHAR(64)")
        except Exception as e:
             print(f"Error altering username type: {e}")

        try:
            await conn.execute(text("ALTER TABLE admins ALTER COLUMN password TYPE VARCHAR(128)"))
            print("Altered password type to VARCHAR(128)")
        except Exception as e:
            print(f"Error altering password type: {e}")
            
        # 3. Update existing passwords to a default value (e.g. '123456')
        # This ensures existing admins can login (username will be their old wallet address)
        default_password_hash = pwd_context.hash("123456")
        try:
            await conn.execute(text(f"UPDATE admins SET password = '{default_password_hash}'"))
            print("Updated existing admins password to '123456'")
        except Exception as e:
            print(f"Error updating passwords: {e}")

    print("Migration completed.")

if __name__ == "__main__":
    asyncio.run(migrate())
