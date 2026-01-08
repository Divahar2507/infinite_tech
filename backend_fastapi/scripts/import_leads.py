import pandas as pd
import sys
import os
import asyncio
from sqlalchemy.future import select
from passlib.context import CryptContext

# Add the parent directory to sys.path to allow importing from app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import AsyncSessionLocal, Base
from app.models import Lead, User

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

async def import_leads():
    # Check if data file exists
    data_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "business_dataset.csv")
    if not os.path.exists(data_file):
        print(f"Error: Data file not found at {data_file}")
        return

    print("Reading CSV data...")
    # Read CSV in chunks
    chunk_size = 1000
    chunks = pd.read_csv(data_file, chunksize=chunk_size)
    
    async with AsyncSessionLocal() as db:
        print("Checking default user...")
        admin_email = "admin@example.com"
        result = await db.execute(select(User).filter(User.email == admin_email))
        admin_user = result.scalars().first()
        
        if not admin_user:
            print(f"Creating default user {admin_email}...")
            hashed_password = pwd_context.hash("admin123")
            admin_user = User(
                email=admin_email,
                password_hash=hashed_password,
                role="admin"
            )
            db.add(admin_user)
            await db.commit()
            await db.refresh(admin_user)
            print("Default user created.")
        else:
            print("Default user exists.")

        total_imported = 0
        
        for chunk in chunks:
            leads_to_insert = []
            for index, row in chunk.iterrows():
                if pd.isna(row.get('BUSINESS NAME')):
                    continue

                location = f"{row.get('MAILING CITY', '')}, {row.get('MAILING STATE', '')}".strip(', ')
                if not location:
                    location = "Global"

                lead = Lead(
                    user_id=admin_user.id,
                    profile_name=str(row.get('BUSINESS NAME', 'Unknown')),
                    industry=str(row.get('SIC NAME1', 'General')),
                    revenue=str(row.get('SALES VOLUME', 'Unknown')),
                    location=location,
                    email=str(row.get('EMAIL', '')) if not pd.isna(row.get('EMAIL')) else None,
                    status="Active"
                )
                leads_to_insert.append(lead)
            
            if leads_to_insert:
                db.add_all(leads_to_insert)
                await db.commit()
                total_imported += len(leads_to_insert)
                print(f"Imported {total_imported} leads so far...")
                
        print(f"Successfully imported total {total_imported} leads.")

if __name__ == "__main__":
    try:
        if sys.platform == 'win32':
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(import_leads())
    except Exception as e:
        print(f"An error occurred: {e}")
