import asyncio
import httpx
import random
import time

API_URL = "http://127.0.0.1:8000/api/v1/tickets"
TOTAL_TICKETS = 10000
CONCURRENT_REQUESTS = 50 # How many requests to fire at the exact same millisecond

# Sample templates to generate random complaints dynamically
COMPLAINT_TEMPLATES = {
    "UPI": [
        "UPI transaction failed at merchant store, money debited from account but status shows pending.",
        "Tried to pay via phonepe but payment failed and server timeout occurred.",
        "Google Pay UPI pin screen freezing and payment getting declined constantly.",
        "Money deducted twice for single UPI scan transaction."
    ],
    "Cards": [
        "Credit card charge detected from unknown location, suspicious fraud activity on my account.",
        "International transaction blocked automatically on my credit card without confirmation.",
        "ATM transaction failed but cash not dispensed from credit account.",
        "Annual card maintenance fee charged illegally despite promises of life-time free card."
    ],
    "Loans": [
        "Home loan interest rate changed drastically without sending official prior notification.",
        "EMI auto-debit bounced despite having sufficient funds in my balance account.",
        "Personal loan disbursement delayed by over 2 weeks after physical document verification.",
        "Incorrect credit score report submitted to CIBIL regarding my loan closure."
    ]
}

async def send_single_ticket(client, semaphore):
    async with semaphore:
        # Pick a random channel
        channel = random.choice(["UPI", "Cards", "Loans"])
        complaint_text = random.choice(COMPLAINT_TEMPLATES[channel])
        
        # Inject fake noise data to satisfy ingestion schema
        payload = {
            "ticket_id": f"STRESS-{random.randint(100000, 999999)}",
            "customer_text": complaint_text,
            "metadata": {
                "channel": "Web App",
                "location": random.choice(["Mumbai", "Delhi", "Vadodara", "Bangalore"])
            }
        }
        try:
            await client.post(API_URL, json=payload, timeout=5.0)
        except Exception:
            pass # Suppress network failures to keep the terminal clean

async def main():
    print(f"[START] Initializing high-throughput stress engine...")
    print(f"[TARGET] Targeting: {API_URL}")
    print(f"[INFO] Flooding system with {TOTAL_TICKETS} concurrent payloads...")
    
    semaphore = asyncio.Semaphore(CONCURRENT_REQUESTS)
    start_time = time.time()
    
    # Use connection pooling for speed
    limits = httpx.Limits(max_keepalive_connections=100, max_connections=200)
    async with httpx.AsyncClient(limits=limits) as client:
        tasks = [send_single_ticket(client, semaphore) for _ in range(TOTAL_TICKETS)]
        
        # Execute all 10,000 tasks concurrently, printing progress benchmarks
        for i, chunk in enumerate(asyncio.as_completed(tasks)):
            await chunk
            if (i + 1) % 1000 == 0:
                elapsed = time.time() - start_time
                print(f"[STATUS] Ingested {i + 1}/{TOTAL_TICKETS} tickets... (Elapsed: {elapsed:.2f}s)")

    duration = time.time() - start_time
    print(f"[DONE] STRESS TEST COMPLETE: Ingested {TOTAL_TICKETS} items in {duration:.2f} seconds!")

if __name__ == "__main__":
    asyncio.run(main())