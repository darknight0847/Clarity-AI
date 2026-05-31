from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import logging

logger = logging.getLogger(__name__)

class DeduplicationEngine:
    def __init__(self):
        logger.info("Loading Sentence-BERT for Vector Generation...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.dimension = 384
        self.index = faiss.IndexFlatIP(self.dimension) 
        self.ticket_store = {}
        self.current_id = 0

    def check_duplicate(self, ticket_id: str, text: str, threshold: float = 0.68, min_floor: float = 0.40) -> dict:
        """
        Evaluates duplicates using a dual-threshold strategy.
        - Above 'threshold': High confidence duplicate.
        - Between 'min_floor' and 'threshold': Low confidence relationship (for debugging).
        - Below 'min_floor': Zero relationship. Completely dropped.
        """
        raw_vector = self.model.encode([text])
        vector = np.array(raw_vector, dtype=np.float32)
        faiss.normalize_L2(vector)
        
        is_duplicate = False
        matched_ticket_id = None
        similarity_score = 0.0
        debug_match = None

        if self.current_id > 0:
            similarities, indices = self.index.search(vector, k=1)
            best_score = float(similarities[0][0])
            best_match_index = indices[0][0]
            
            # CRITICAL ENHANCEMENT: Only evaluate if it clears the absolute noise floor
            if best_match_index != -1 and best_score >= min_floor:
                similarity_score = round(best_score, 4)
                potential_match = self.ticket_store[best_match_index]['ticket_id']
                
                if best_score >= threshold:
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
        self.ticket_store[self.current_id] = {"ticket_id": ticket_id, "text": text}
        self.current_id += 1
        
        return {
            "is_duplicate": is_duplicate,
            "matched_ticket_id": matched_ticket_id,
            "similarity_score": similarity_score,
            "debug_closest_match": debug_match
        }