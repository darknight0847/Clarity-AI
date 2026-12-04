from transformers import (
    pipeline,
    BertTokenizer,
    BertForSequenceClassification
)
import logging

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    def __init__(self):
        logger.info("Loading FinBERT Sentiment Engine...")

        model_name = "yiyanghkust/finbert-tone"

        try:
            # Explicit loading for FinBERT
            tokenizer = BertTokenizer.from_pretrained(model_name)

            model = BertForSequenceClassification.from_pretrained(
                model_name
            )

            self.analyzer = pipeline(
                task="sentiment-analysis",
                model=model,
                tokenizer=tokenizer,
                return_all_scores=False
            )

            logger.info("FinBERT loaded successfully.")
            self.cache = {}

        except Exception as e:
            logger.error(f"Failed to load FinBERT: {e}")
            raise

    def get_urgency(self, text: str) -> dict:
        """
        Analyze financial sentiment and assign urgency.
        """
        if text in self.cache:
            return self.cache[text]

        result = self.analyzer(text)[0]

        # Normalize label
        label = result["label"].lower()
        confidence = float(result["score"])

        urgency_map = {
            "negative": 1.0,
            "neutral": 0.5,
            "positive": 0.1
        }

        urgency = urgency_map.get(label, 0.5)

        output = {
            "sentiment": label.capitalize(),
            "confidence": round(confidence, 4),
            "urgency_metric": urgency
        }
        self.cache[text] = output
        return output