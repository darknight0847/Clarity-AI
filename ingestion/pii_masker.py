import re
import spacy

# Load spaCy NLP model safely
nlp = spacy.load("en_core_web_sm")

def mask_pii(text: str) -> str:
    """
    Takes raw complaint text and scrubs PII using Regex and NER.
    Order matters: Replace patterns first, then run NER on the remainder.
    """
    # 1. Mask Aadhaar (12 digits, often formatted as 4-4-4)
    text = re.sub(r'\b\d{4}\s\d{4}\s\d{4}\b', '[AADHAAR_REDACTED]', text)
    text = re.sub(r'\b\d{12}\b', '[AADHAAR_REDACTED]', text)
    
    # 2. Mask Indian PAN Cards (5 Letters, 4 Digits, 1 Letter)
    text = re.sub(r'\b[A-Z]{5}\d{4}[A-Z]{1}\b', '[PAN_REDACTED]', text, flags=re.IGNORECASE)
    
    # 3. Mask standard Phone Numbers (10 digits)
    text = re.sub(r'\b\d{10}\b', '[PHONE_REDACTED]', text)
    
    # 4. Mask standard Account / Credit Card numbers (13-16 digits)
    text = re.sub(r'\b\d{13,16}\b', '[ACCOUNT_REDACTED]', text)
    
    # 5. Mask Names using spaCy Named Entity Recognition
    # Convert to Title Case temporarily so spaCy can detect lowercase names
    doc = nlp(text.title())
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            # Replace the matched name case-insensitively in the original text
            pattern = re.compile(re.escape(ent.text), re.IGNORECASE)
            text = pattern.sub('[NAME_REDACTED]', text)
            
    return text