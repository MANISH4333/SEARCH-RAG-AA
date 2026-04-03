"""
AI Insights Engine Module
Generates smart summaries, step-by-step instructions,
key concepts, related queries, and confidence scores.
"""

import logging
from typing import List, Dict, Optional

from groq import Groq

from config import GROQ_API_KEY, GROQ_MODEL, MAX_TOKENS, TEMPERATURE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class InsightsEngine:
    """
    Generates AI-powered insights for search results
    using the Groq LLM API.
    """

    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)

    def generate_insights(
        self,
        query: str,
        search_results: List[Dict],
        query_type: str = "informational"
    ) -> Dict:
        """
        Generate comprehensive insights for a query based on search results.

        Returns:
            - summary: Smart summary of the answer
            - steps: Step-by-step instructions (if procedural)
            - key_concepts: List of relevant tags/concepts
            - related_queries: Suggested follow-up queries
            - confidence: Confidence score (0-1)
        """
        if not search_results:
            return self._empty_insights(query)

        # Build context from search results
        context = self._build_context(search_results[:5])

        # Calculate confidence based on search scores
        confidence = self._calculate_confidence(search_results)

        # Generate insights using LLM
        prompt = self._build_insights_prompt(query, context, query_type)

        try:
            response = self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an AI documentation analyst for Automation Anywhere. "
                            "Generate structured insights based on the provided documentation context. "
                            "Always respond in the exact JSON format requested. "
                            "Be accurate and concise."
                        )
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                response_format={"type": "json_object"}
            )

            import json
            insights = json.loads(response.choices[0].message.content)

            # Ensure all required fields exist
            return {
                "summary": insights.get("summary", "No summary available."),
                "steps": insights.get("steps", []),
                "key_concepts": insights.get("key_concepts", []),
                "related_queries": insights.get("related_queries", []),
                "confidence": round(confidence, 2),
                "query_type": query_type,
                "sources_used": len(search_results[:5])
            }

        except Exception as e:
            logger.error(f"Insight generation failed: {e}")
            return self._fallback_insights(query, search_results, confidence)

    def _build_context(self, results: List[Dict]) -> str:
        """Build context string from top search results."""
        context_parts = []
        for i, result in enumerate(results, 1):
            context_parts.append(
                f"[Source {i}: {result.get('title', 'Untitled')}]\n"
                f"URL: {result.get('url', 'N/A')}\n"
                f"{result.get('content', '')}\n"
            )
        return "\n---\n".join(context_parts)

    def _build_insights_prompt(
        self, query: str, context: str, query_type: str
    ) -> str:
        """Build the prompt for insight generation."""
        return f"""Based on the following documentation context, generate insights for the user's query.

User Query: "{query}"
Query Type: {query_type}

Documentation Context:
{context}

Generate a JSON response with these exact fields:
{{
    "summary": "A concise 2-3 sentence smart summary answering the query",
    "steps": ["Step 1: ...", "Step 2: ...", "..."],
    "key_concepts": ["concept1", "concept2", "concept3", "concept4", "concept5"],
    "related_queries": ["related query 1", "related query 2", "related query 3"]
}}

Rules:
- summary: Must directly answer the query in 2-3 clear sentences
- steps: Provide 3-8 actionable steps. If the query is informational, provide learning steps
- key_concepts: Extract 3-7 key technical terms/concepts as tags
- related_queries: Suggest 3 follow-up questions the user might ask next
"""

    def _calculate_confidence(self, results: List[Dict]) -> float:
        """
        Calculate confidence score based on search result quality.
        Higher scores from search = higher confidence.
        """
        if not results:
            return 0.0

        top_scores = [r.get("final_score", 0) for r in results[:3]]
        avg_top = sum(top_scores) / len(top_scores) if top_scores else 0

        # Scale to 0-1 range (search scores are already 0-1 from normalization)
        confidence = min(0.98, max(0.1, avg_top * 0.8 + 0.2))

        return confidence

    def _empty_insights(self, query: str) -> Dict:
        """Return empty insights when no results are found."""
        return {
            "summary": f"No documentation found matching '{query}'. Try rephrasing your query or using different keywords.",
            "steps": [],
            "key_concepts": [],
            "related_queries": [
                "What is Automation Anywhere?",
                "How to create a bot?",
                "Control Room overview"
            ],
            "confidence": 0.0,
            "query_type": "unknown",
            "sources_used": 0
        }

    def _fallback_insights(
        self, query: str, results: List[Dict], confidence: float
    ) -> Dict:
        """Generate basic insights without LLM when API fails."""
        # Extract key concepts from result titles
        titles = [r.get("title", "") for r in results[:5]]
        key_concepts = list(set(
            word.lower()
            for title in titles
            for word in title.split()
            if len(word) > 3
        ))[:7]

        # Use first result's content as summary
        summary = results[0].get("content", "")[:300] + "..." if results else ""

        return {
            "summary": summary,
            "steps": ["Search the documentation for more details"],
            "key_concepts": key_concepts,
            "related_queries": [
                f"What is {key_concepts[0]}?" if key_concepts else "Automation Anywhere overview",
                "How to get started?",
                "Best practices"
            ],
            "confidence": round(confidence * 0.7, 2),  # Lower confidence for fallback
            "query_type": "informational",
            "sources_used": len(results[:5])
        }


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
insights_engine = InsightsEngine()
