import pandas as pd
import random
from faker import Faker
from datetime import datetime, timedelta

fake = Faker('en_IN') # Localized to India for realistic names, locations, and banking entities

# Configuration
NUM_RECORDS = 50
CHANNELS = ['Twitter', 'Email', 'SMS', 'App_Portal']
REGIONS = ['Mumbai', 'Delhi', 'Vadodara', 'Bangalore', 'Chennai']

# High-density PII templates
TEMPLATES = [
    "Hi, I am {name}. My bank account {account_no} was debited Rs. {amount} at the {region} branch but cash was not dispensed. Aadhaar: {aadhaar}, PAN: {pan}, Phone: {phone}.",
    "My name is {name}. UPI transaction failed but Rs. {amount} deducted. Txn ID {txn_id}. Mobile: {phone}, Aadhaar: {aadhaar}.",
    "This is {name}. Mera credit card {account_no} block ho gaya hai without reason. Registered mobile: {phone}. PAN card: {pan}.",
    "Getting an error when paying loan EMI for account {account_no}. Contact borrower {name} at {phone}. My Aadhaar number is {aadhaar}.",
    "Fraud alert! Swiped Rs. {amount} on card ending {last_four}. Cardholder: {name}. Registered phone: {phone}. PAN card: {pan}.",
    "KYC verification update pending for account {account_no}. Customer: {name}, Phone: {phone}, Aadhaar: {aadhaar}, PAN: {pan}."
]

def generate_complaints(num_records):
    data = []
    start_date = datetime.now() - timedelta(days=30)
    
    for _ in range(num_records):
        region = random.choice(REGIONS)
        template = random.choice(TEMPLATES)
        
        name = fake.name()
        
        aadhaar_spaced = f"{random.randint(1000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)}"
        aadhaar_unspaced = f"{random.randint(100000000000, 999999999999)}"
        aadhaar = random.choice([aadhaar_spaced, aadhaar_unspaced])
        
        pan = fake.bothify(text='?????####?').upper()
        if random.choice([True, False]):
            pan = pan.lower()
            
        phone = fake.phone_number()
        phone = "".join(filter(str.isdigit, phone))[-10:]
        
        # Generate raw text filled with actual Indian PII
        raw_text = template.format(
            name=name,
            account_no=fake.bban(),
            amount=random.randint(500, 50000),
            region=region,
            txn_id=fake.uuid4()[:12],
            phone=phone,
            last_four=str(random.randint(1000, 9999)),
            aadhaar=aadhaar,
            pan=pan
        )
        
        data.append({
            "ticket_id": f"TCK-{fake.uuid4()[:8].upper()}",
            "timestamp": fake.date_time_between(start_date=start_date, end_date='now').isoformat(),
            "channel": random.choice(CHANNELS),
            "region": region,
            "branch_code": f"BR-{region[:3].upper()}-{random.randint(10, 99)}",
            "raw_text": raw_text
        })
        
    return pd.DataFrame(data)

if __name__ == "__main__":
    print(f"Generating {NUM_RECORDS} difficult synthetic complaints...")
    df = generate_complaints(NUM_RECORDS)
    df.to_csv("data/mock_banking_complaints.csv", index=False)
    print("Success! Data saved to data/mock_banking_complaints.csv")