from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.data_dictionary import DataDictionary


class DataDictionaryService:
    async def get_data_dictionary_value(
        self,
        session: AsyncSession,
        name: str,
        default: Optional[Decimal] = None,
    ) -> Decimal:
        result = await session.execute(
            select(DataDictionary).where(
                DataDictionary.name == name,
            )
        )
        item = result.scalar_one_or_none()
        if not item or item.value is None:
            return default if default is not None else Decimal("0")
        try:
            return Decimal(item.value)
        except Exception:
            return default if default is not None else Decimal("0")

    async def get_data_dictionary_string(
        self,
        session: AsyncSession,
        name: str,
        default: Optional[str] = None,
    ) -> str:
        result = await session.execute(
            select(DataDictionary).where(
                DataDictionary.name == name,
            )
        )
        item = result.scalar_one_or_none()
        if not item or item.value is None:
            return default if default is not None else ""
        return str(item.value)
