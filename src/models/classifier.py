from transformers import pipeline
import logging

logger = logging.getLogger(__name__)

class IntentClassifier:
    def __init__(self):
        logger.info("Loading Zero-Shot Intent Classifier...")
        # Using a lightweight zero-shot model for rapid local execution
        self.classifier = pipeline("zero-shot-classification", model="valhalla/distilbart-mnli-12-3")
        
        # Macro banking workflows
        self.categories = [
            "Loans and Mortgages", 
            "Account Management", 
            "Credit Cards", 
            "UPI and Digital Payments", 
            "KYC and Onboarding"
        ]

    def classify(self, text: str) -> dict:
        """Predicts the banking workflow category for the given text."""
        result = self.classifier(text, self.categories)
        # The pipeline returns categories sorted by confidence
        top_category = result['labels'][0]
        top_score = result['scores'][0]
        
        return {
            "workflow_category": top_category,
            "confidence": round(top_score, 4)
        }