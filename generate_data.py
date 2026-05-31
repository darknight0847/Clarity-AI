import pandas as pd
import random
from faker import Faker
from datetime import datetime, timedelta

fake = Faker('en_IN') # Localized to India for realistic names/locations

# Configuration
NUM_RECORDS = 5000
CHANNELS = ['Twitter', 'Email', 'SMS', 'App_Portal']
REGIONS = ['Mumbai', 'Delhi', 'Vadodara', 'Bangalore', 'Chennai']

# Realistic FinTech/Banking complaint templates (including Hinglish)
TEMPLATES = [
    "My account {account_no} was debited Rs. {amount} at the {region} branch ATM but cash was not dispensed! Faulty machine!",
    "UPI transaction of INR {amount} failed but money deducted. Transaction ID {txn_id}. Please refund ASAP.",
    "Mera credit card block ho gaya hai without any reason. Phone number: {phone}.",
    "Getting a server error when trying to pay my loan EMI. The deadline is tomorrow! Account: {account_no}.",
    "Fraud alert! Someone swiped Rs. {amount} from my debit card ending in {last_four}. Help!",
    "Bhai, {region} branch me server down hai kya? App is not opening since morning.",
    "Need to update my KYC. My Aadhaar number is {aadhaar} and PAN is {pan}.",
    "I was charged a hidden fee of Rs. {amount} for IMPS transfer. Please explain this."
]

def generate_complaints(num_records):
    data = []
    start_date = datetime.now() - timedelta(days=30)
    
    for _ in range(num_records):
        region = random.choice(REGIONS)
        template = random.choice(TEMPLATES)
        
        # Generate fake PII for Layer 1 to catch later
        raw_text = template.format(
            account_no=fake.bban(),
            amount=random.randint(500, 50000),
            region=region,
            txn_id=fake.uuid4()[:12],
            phone=fake.phone_number(),
            last_four=str(random.randint(1000, 9999)),
            aadhaar=f"{random.randint(1000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)}",
            pan=fake.bothify(text='?????####?').upper()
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
    print(f"Generating {NUM_RECORDS} synthetic complaints...")
    df = generate_complaints(NUM_RECORDS)
    df.to_csv("data/mock_banking_complaints.csv", index=False)
    print("Success! Data saved to data/mock_banking_complaints.csv")