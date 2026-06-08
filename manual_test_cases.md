# 🧪 ClarityAI: Comprehensive Local Manual Test Plan

To validate the robustness of the ClarityAI platform before production deployment, you can manually execute these **16 edge-case tests** directly from your React Operations Dashboard. 

These tests require **no external synthetic data scripts**. You will use the **"Telemetry Ingestion & Simulation"** tab in the dashboard to inject custom payloads and observe the real-time effects on the **Live Activity Feed** and **Active Systemic Clusters**.

---

## Category 1: PII Masking & Data Redaction (Layer 1)
*Goal: Ensure the security gateway aggressively strips sensitive Indian financial data before it hits the database.*

| Test | Input Payload (Paste into Simulator) | Expected Output & Behavior |
| :--- | :--- | :--- |
| **1. The PII Overload** | "My name is Dev Patel. My Aadhaar is 1234 5678 9012, PAN is ABCDE1234F. My phone is 9876543210 and account is 1234567890123." | The Activity Feed shows the exact text but completely scrubbed: `[NAME_REDACTED]`, `[AADHAAR_REDACTED]`, `[PAN_REDACTED]`, `[PHONE_REDACTED]`, `[ACCOUNT_REDACTED]`. |
| **2. Formatting Evasion** | "Aadhaar: 123456789012 (no spaces). PAN: abcde1234f (lowercase). Name: dev patel." | PAN and Aadhaar should still be masked despite alternative formats. (*Note: if spaCy misses the lowercase name, it highlights a known NLP limitation worth documenting*). |
| **3. False Positive Check** | "I waited 10000000000 seconds on hold and lost Rs 50000. Error code 123456789." | These numbers should **NOT** be redacted. They do not match the strict 10/12/13+ digit patterns or specific PAN formulas. |

---

## Category 2: AI Intent & Sentiment Routing (Layer 2)
*Goal: Test the limits of the FinBERT sentiment engine and DistilBART zero-shot classifier.*

| Test | Input Payload | Expected Output & Behavior |
| :--- | :--- | :--- |
| **4. The Sarcasm Test** | "Wow, fantastic job locking my account! I am absolutely thrilled that I cannot pay my rent today. Amazing service!" | Feed shows the ticket. Watch the Urgency Index KPI. The AI might route this as `Positive` (low urgency) due to the sarcasm. This is a classic NLP edge case. |
| **5. Hinglish Processing** | "Mera account se paise kat gaye hai par merchant ko nahi mila. UPI server down hai kya?" | Despite being in Hinglish, the Zero-Shot classifier should successfully interpret context and route it to **UPI and Digital Payments**. |
| **6. Total Ambiguity** | "It is completely broken. Fix it now. I am angry." | Lacks any keywords like "card" or "loan". Check the activity feed to see which workflow DistilBART defaults to (usually defaults to lowest-confidence category like Account Management). |

---

## Category 3: Vector Deduplication & Clustering (Layer 3)
*Goal: Verify FAISS inner-product calculations and the Dual-Threshold strategy.*

| Test | Input Payload & Actions | Expected Output & Behavior |
| :--- | :--- | :--- |
| **7. The Identical Flood** | Select `UPI`. Paste "Credit card charged twice at Starbucks" and rapidly click Inject 3 times. | All 3 tickets must land in the **exact same cluster**. The Deduplication Rate KPI should instantly jump. |
| **8. Semantic Siblings** | 1. Submit: "Home loan EMI auto-debit failed."<br>2. Submit: "Mortgage monthly payment bounced due to server error." | Both should cluster together under **Loans** despite using completely different vocabulary, proving semantic Cosine Similarity works ($>0.68$). |
| **9. The Noise Floor Distinction** | 1. Submit: "UPI payment failed at merchant."<br>2. Submit: "Credit card failed at merchant." | Despite structural similarity, the embeddings should fall below the $0.68$ threshold. It should create **two separate clusters** (one UPI, one Cards). |
| **10. Zero Similarity** | Inject random keyboard smash: "asdfghjkl zxcvbnm." | Should form a completely new cluster with a "Low / Below noise floor" match percentage in the activity feed. |

---

## Category 4: Decision Engine & Escalation (Layer 4)
*Goal: Ensure automation triggers correctly based on database state.*

| Test | Input Payload & Actions | Expected Output & Behavior |
| :--- | :--- | :--- |
| **11. The Threshold Breach** | Ensure a cluster has exactly 2 tickets. Inject a 3rd ticket that semantically matches it. | The moment the 3rd ticket hits, the cluster card status MUST change to `Escalated_to_Engineering` (pulsing red). The LLM Summary box must automatically populate. |
| **12. Post-Escalation Overload** | Inject a 4th and 5th ticket into an already escalated cluster. | Ticket count increases to 4 and 5, but the system should **NOT** crash or re-trigger the heavy GenAI process. It should remain stably Escalated. |
| **13. Manual Override** | Find a new cluster with only 1 ticket. Click the yellow **"Trigger GenAI Synthesis"** button manually. | It instantly bypasses the size threshold, escalates the cluster to red, and generates the LLM text. |
| **14. Resolved Ghost Re-opening**| Click **"Resolve & Close"** on an active cluster (it disappears). Then, inject a new ticket that semantically matches the resolved one. | A **brand new cluster** should be created. The backend query should filter out `Resolved` clusters, ensuring closed issues aren't accidentally reopened. |

---

## Category 5: Frontend UI/UX Stability
*Goal: Ensure the React dashboard doesn't break under bad user inputs.*

| Test | Input Payload & Actions | Expected Output & Behavior |
| :--- | :--- | :--- |
| **15. The Empty Payload** | Clear the text box completely and try to click "Inject Simulated Ticket". | The button should be visibly disabled. Clicking it should do nothing (no API error thrown, no React crash). |
| **16. Extreme String Length** | Paste a massive 1,500+ word block of text (like Lorem Ipsum) and inject. | The database must ingest it without throwing a SQL length error. The UI feed should truncate it nicely (using CSS `line-clamp`). The AI embedding engine will likely truncate it internally to 512 tokens without crashing. |

---

### How to Execute:
1. Open your dashboard at `http://localhost:5173/`.
2. Go to the **Telemetry Ingestion & Simulation** tab.
3. Select a category, paste the text from the tables above into the "Complaint Text" box, and hit **Inject Simulated Ticket**.
4. Watch the **Live Activity Feed** on the right side and the **Active Systemic Clusters** tab to verify the expected behavior!
