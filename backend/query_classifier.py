"""
Query Classification Module
Classifies user queries into: informational, procedural, troubleshooting.
Used to adapt response format and search strategy.
"""

import re
import logging
from typing import Dict, List

from config import QUERY_PATTERNS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class QueryClassifier:
    """
    Classifies user queries by intent type to adapt
    the AI response format and search behavior.
    """

    def __init__(self):
        self.patterns = QUERY_PATTERNS

    def classify(self, query: str) -> Dict:
        """
        Classify a query into one of three categories:
        - informational: "what is X?", "explain Y"
        - procedural: "how to do X?", "steps for Y"
        - troubleshooting: "why does X fail?", "error in Y"

        Returns dict with category, confidence, and metadata.
        """
        query_lower = query.lower().strip()

        # Score each category based on pattern matches
        scores = {}
        matched_patterns = {}

        for category, patterns in self.patterns.items():
            score = 0
            matches = []
            for pattern in patterns:
                if pattern in query_lower:
                    score += 1
                    matches.append(pattern)
            scores[category] = score
            matched_patterns[category] = matches

        # Determine winner
        max_score = max(scores.values()) if scores else 0

        if max_score == 0:
            # No pattern matched — default to informational
            category = "informational"
            confidence = 0.4
        else:
            category = max(scores, key=scores.get)
            # Confidence based on how many patterns matched vs. total
            total_patterns = len(self.patterns[category])
            confidence = min(0.95, 0.5 + (scores[category] / total_patterns))

        # Generate response format hints
        response_hints = self._get_response_hints(category)

        return {
            "category": category,
            "confidence": round(confidence, 2),
            "matched_patterns": matched_patterns.get(category, []),
            "all_scores": {k: v for k, v in scores.items()},
            "response_format": response_hints,
            "original_query": query
        }

    def _get_response_hints(self, category: str) -> Dict:
        """
        Return formatting hints for AI responses based on query type.
        """
        hints = {
            "informational": {
                "format": "explanation",
                "include": [
                    "definition", "key_concepts", "examples",
                    "related_topics"
                ],
                "tone": "educational",
                "structure": "Start with a clear definition, expand with details"
            },
            "procedural": {
                "format": "step_by_step",
                "include": [
                    "prerequisites", "numbered_steps", "code_examples",
                    "expected_outcomes", "tips"
                ],
                "tone": "instructional",
                "structure": "List prerequisites, then provide numbered steps"
            },
            "troubleshooting": {
                "format": "diagnostic",
                "include": [
                    "possible_causes", "diagnostic_steps",
                    "solutions", "prevention"
                ],
                "tone": "supportive",
                "structure": "Identify common causes, then systematic solutions"
            }
        }
        return hints.get(category, hints["informational"])

    def extract_key_terms(self, query: str) -> List[str]:
        """
        Extract key terms from query for search enhancement.
        Removes stop words and query markers.
        """
        stop_words = {
            "what", "how", "why", "when", "where", "which", "who",
            "is", "are", "was", "were", "be", "been", "being",
            "do", "does", "did", "can", "could", "should", "would",
            "the", "a", "an", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "and", "or", "not", "i",
            "it", "this", "that", "my", "your", "me", "you"
        }

        # Tokenize and filter
        words = re.findall(r'\b\w+\b', query.lower())
        key_terms = [w for w in words if w not in stop_words and len(w) > 2]

        return key_terms


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
query_classifier = QueryClassifier()
