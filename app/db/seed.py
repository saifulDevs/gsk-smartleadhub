import asyncio
from sqlalchemy import select
from app.db.database import AsyncSessionLocal, engine, Base
from app.models.models import Officer

INITIAL_OFFICERS = [
    {"name": "Rahim Ahmed", "phone": "+8801700000001", "is_active": True},
    {"name": "Karim Hasan", "phone": "+8801800000002", "is_active": True},
    {"name": "Nusrat Jahan", "phone": "+8801900000003", "is_active": True},
]

async def seed_data():
    """Seeds initial active Marketing Officers into database."""
    print("Creating database tables if not present...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        print("Checking initial officer records...")
        for data in INITIAL_OFFICERS:
            result = await session.execute(
                select(Officer).where(Officer.phone == data["phone"])
            )
            existing = result.scalar_one_or_none()
            if not existing:
                officer = Officer(**data)
                session.add(officer)
                print(f"Added officer: {data['name']} ({data['phone']})")
            else:
                print(f"Officer already exists: {data['name']}")

        await session.commit()
    print("Seeding completed successfully!")
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_data())
