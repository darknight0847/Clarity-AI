from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import logging
import json
import os

logger = logging.getLogger(__name__)

# Paths for persisted FAISS state — stored in the project root's cache/ dir
FAISS_INDEX_PATH = "cache/faiss_index.bin"
TICKET_STORE_PATH = "cache/ticket_store.json"


class DeduplicationEngine:
    def __init__(self):
        logger.info("Loading Sentence-BERT for Vector Generation...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.dimension = 384

        # Ensure the cache directory exists
        os.makedirs("cache", exist_ok=True)

        # --- PERSISTENCE: Load from disk if a saved state exists ---
        if os.path.exists(FAISS_INDEX_PATH) and os.path.exists(TICKET_STORE_PATH):
            logger.info("Persistent FAISS state found. Loading from disk...")
            self.index = faiss.read_index(FAISS_INDEX_PATH)

            with open(TICKET_STORE_PATH, "r") as f:
                # JSON keys are always strings, so we convert back to int for the dict
                raw_store = json.load(f)
                self.ticket_store = {int(k): v for k, v in raw_store.items()}

            self.current_id = self.index.ntotal
            logger.info(f"FAISS index restored with {self.current_id} vectors from previous session.")
        else:
            logger.info("No saved state found. Initializing a fresh FAISS index.")
            self.index = faiss.IndexFlatIP(self.dimension)
            self.ticket_store = {}
            self.current_id = 0
        self.vector_cache = {}

    def _persist_state(self):
        """Saves the current FAISS index and ticket store to disk after every write."""
        faiss.write_index(self.index, FAISS_INDEX_PATH)
        with open(TICKET_STORE_PATH, "w") as f:
            json.dump(self.ticket_store, f)

    def check_duplicate(self, ticket_id: str, text: str, category: str = None, threshold: float = 0.54, min_floor: float = 0.30) -> dict:
        """
        Evaluates duplicates using a dual-threshold strategy.
        - Above 'threshold': High confidence duplicate.
        - Between 'min_floor' and 'threshold': Low confidence relationship (for debugging).
        - Below 'min_floor': Zero relationship. Completely dropped.
        """
        if text in self.vector_cache:
            vector = self.vector_cache[text]
        else:
            raw_vector = self.model.encode([text])
            vector = np.array(raw_vector, dtype=np.float32)
            faiss.normalize_L2(vector)
            self.vector_cache[text] = vector
        
        is_duplicate = False
        matched_ticket_id = None
        similarity_score = 0.0
        debug_match = None

        if self.current_id > 0:
            similarities, indices = self.index.search(vector, k=1)
            best_score = float(similarities[0][0])
            best_match_index = indices[0][0]
            
            # CRITICAL ENHANCEMENT: Only evaluate if it clears the absolute noise floor
            if best_match_index != -1:
                potential_match = self.ticket_store[best_match_index]['ticket_id']
                potential_match_category = self.ticket_store[best_match_index].get('category')
                
                # Weighted Semantic-Categorical Scoring:
                # Apply a penalty of 0.30 if the categories differ.
                raw_score = best_score
                if category and potential_match_category and category != potential_match_category:
                    raw_score = max(0.0, raw_score - 0.30)
                
                if raw_score >= min_floor:
                    similarity_score = round(raw_score, 4)
                    
                    # Dynamic Thresholding: If both tickets are in the same category,
                    # we can lower the threshold to 0.42 to capture semantic siblings.
                    effective_threshold = threshold
                    if category and potential_match_category and category == potential_match_category:
                        effective_threshold = 0.42
                    
                    if raw_score >= effective_threshold:
                        is_duplicate = True
                        matched_ticket_id = potential_match
                    else:
                        # It's related, but not a duplicate
                        debug_match = potential_match
                else:
                    # If it's below the floor, we don't even expose the similarity score.
                    # It is treated mathematically as completely unrelated (0.0).
                    similarity_score = 0.0

        # Add the vector to the index for future comparisons
        self.index.add(vector)
        self.ticket_store[self.current_id] = {"ticket_id": ticket_id, "text": text, "category": category}
        self.current_id += 1

        # --- PERSISTENCE: Save the updated state to disk immediately ---
        self._persist_state()
        
        return {
            "is_duplicate": is_duplicate,
            "matched_ticket_id": matched_ticket_id,
            "similarity_score": similarity_score,
            "debug_closest_match": debug_match
        }