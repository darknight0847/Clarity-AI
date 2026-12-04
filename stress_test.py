import asyncio
import httpx
import random
import time
from faker import Faker

fake = Faker('en_IN') # Localized to India for realistic names, regions, etc.

API_URL = "http://127.0.0.1:8000/api/v1/tickets"
TOTAL_TICKETS = 50
CONCURRENT_REQUESTS = 5 # Adjusted down for 50 tickets

# Difficult templates containing multiple PII fields (names, phone, Aadhaar, PAN, accounts)
COMPLAINT_TEMPLATES = {
    "UPI": [
        "Hello, my name is {name}. I tried to make a UPI payment of Rs. {amount} but the transaction failed. My Aadhaar number is {aadhaar} and my PAN card is {pan}. Please look into this. Phone: {phone}.",
        "This is urgent! My transaction of Rs. {amount} failed but money was deducted from my account {account_no}. User name is {name}, phone {phone}, and PAN {pan}.",
        "I am {name}. UPI transaction ID {txn_id} got failed but my balance was debited. Mobile: {phone}, Aadhaar number: {aadhaar}."
    ],
    "Cards": [
        "Mera name {name} hai. Fraud alert! Someone swiped Rs. {amount} from my debit card {account_no}. Contact me at {phone} immediately. My PAN is {pan}.",
        "Credit card charge detected from unknown location on account ending in {last_four}. Cardholder: {name}. Aadhaar is {aadhaar} and registered mobile is {phone}.",
        "International transaction was blocked on my card. I am {name}, PAN {pan}, and phone number {phone}. Card number: {account_no}."
    ],
    "Loans": [
        "EMI auto-debit of Rs. {amount} failed for loan account {account_no}. Phone: {phone}, borrower: {name}. PAN card is {pan}.",
        "Personal loan closure document delayed. I am {name}. Aadhaar number is {aadhaar} and PAN is {pan}. Help me close this.",
        "My home loan account {account_no} was charged extra interest. Registered name is {name}, phone: {phone}, Aadhaar: {aadhaar}."
    ]
}

async def send_single_ticket(client, semaphore, index):
    async with semaphore:
        # Pick a random category
        category = random.choice(["UPI", "Cards", "Loans"])
        template = random.choice(COMPLAINT_TEMPLATES[category])
        
        # Generate Indian PII
        name = fake.name()
        
        # Test spaced (e.g. 5432 9876 1234) and unspaced (e.g. 987654321012) Aadhaar formats
        aadhaar_spaced = f"{random.randint(1000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)}"
        aadhaar_unspaced = f"{random.randint(100000000000, 999999999999)}"
        aadhaar = random.choice([aadhaar_spaced, aadhaar_unspaced])
        
        # Test mixed case PAN cards
        pan = fake.bothify(text='?????####?').upper()
        if random.choice([True, False]):
            pan = pan.lower()
            
        phone = fake.phone_number()
        # Clean to a standard 10 digit number
        phone = "".join(filter(str.isdigit, phone))[-10:]
        
        account_no = fake.bban()
        last_four = str(random.randint(1000, 9999))
        amount = random.randint(500, 50000)
        txn_id = fake.uuid4()[:12]
        
        # Fill template with PII
        complaint_text = template.format(
            name=name,
            aadhaar=aadhaar,
            pan=pan,
            phone=phone,
            account_no=account_no,
            last_four=last_four,
            amount=amount,
            txn_id=txn_id
        )
        
        payload = {
            "ticket_id": f"STRESS-{random.randint(100000, 999999)}",
            "customer_text": complaint_text,
            "metadata": {
                "channel": random.choice(["Web App", "App_Portal", "SMS"]),
                "location": random.choice(["Mumbai", "Delhi", "Vadodara", "Bangalore", "Chennai"])
            }
        }
        
        try:
            await client.post(API_URL, json=payload, timeout=10.0)
        except Exception as e:
            print(f"Request {index} failed: {e}")

async def main():
    print(f"[START] Initializing difficult PII stress engine...")
    print(f"[TARGET] Targeting: {API_URL}")
    print(f"[INFO] Ingesting {TOTAL_TICKETS} highly-sensitive payloads...")
    
    semaphore = asyncio.Semaphore(CONCURRENT_REQUESTS)
    start_time = time.time()
    
    limits = httpx.Limits(max_keepalive_connections=20, max_connections=50)
    async with httpx.AsyncClient(limits=limits) as client:
        tasks = [send_single_ticket(client, semaphore, i) for i in range(TOTAL_TICKETS)]
        
        # Execute all 50 tasks concurrently, printing progress benchmarks every 10 tickets
        for i, chunk in enumerate(asyncio.as_completed(tasks)):
            await chunk
            if (i + 1) % 10 == 0:
                elapsed = time.time() - start_time
                print(f"[STATUS] Ingested {i + 1}/{TOTAL_TICKETS} tickets... (Elapsed: {elapsed:.2f}s)")

    duration = time.time() - start_time
    print(f"[DONE] STRESS TEST COMPLETE: Ingested {TOTAL_TICKETS} items in {duration:.2f} seconds!")

if __name__ == "__main__":
    asyncio.run(main())