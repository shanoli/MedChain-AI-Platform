
import asyncio
from backend.models.database import get_db, Store, Medicine, Staff, Alert, User
from sqlalchemy import select

async def check():
    async for db in get_db():
        # Check Stores
        stores = (await db.execute(select(Store))).scalars().all()
        print(f"Stores: {len(stores)}")
        for s in stores:
            print(f"  - {s.store_id}: {s.store_name}")
            
        # Check Medicines
        meds = (await db.execute(select(Medicine))).scalars().all()
        print(f"Medicines: {len(meds)}")
        
        # Check User roles
        users = (await db.execute(select(User))).scalars().all()
        print(f"Users: {len(users)}")
        for u in users:
            print(f"  - {u.email}: {u.role} (Store: {u.store_id or 'HQ'})")
            
        await db.close()
        break

if __name__ == "__main__":
    asyncio.run(check())
