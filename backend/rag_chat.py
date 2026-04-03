"""
RAG Chat Assistant Module
Implements Retrieval-Augmented Generation chat using Groq LLM.
Provides citations, highlighted sources, and follow-up questions.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from groq import Groq

from config import GROQ_API_KEY, GROQ_MODEL, MAX_TOKENS, TEMPERATURE, RAG_SYSTEM_PROMPT
from search_engine import search_engine
from query_classifier import query_classifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RAGChatAssistant:
    """
    RAG-based chat assistant that retrieves relevant documentation
    and generates contextual answers using Groq LLM.
    """

    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.conversation_history: Dict[str, List[Dict]] = {}  # session_id -> messages
        self.max_history = 10  # Keep last N messages per session

    def chat(
        self,
        query: str,
        session_id: str = "default",
        top_k: int = 5
    ) -> Dict:
        """
        Process a chat query:
        1. Classify the query
        2. Retrieve relevant documents
        3. Generate response with citations
        4. Suggest follow-up questions

        Returns structured response with answer, citations, and follow-ups.
        """
        start_time = datetime.now()

        # Step 1: Classify query intent
        classification = query_classifier.classify(query)
        query_type = classification["category"]

        # Step 2: Retrieve relevant documents
        search_results = search_engine.hybrid_search(query, top_k=top_k)

        # Step 3: Build context from search results
        context = self._build_context(search_results)
        sources = self._extract_sources(search_results)

        # Step 4: Get conversation history
        history = self.conversation_history.get(session_id, [])

        # Step 5: Generate response using LLM
        response_text, follow_ups = self._generate_response(
            query, context, query_type, history
        )

        # Step 6: Update conversation history
        self._update_history(session_id, query, response_text)

        # Calculate processing time
        elapsed = (datetime.now() - start_time).total_seconds()

        return {
            "answer": response_text,
            "citations": sources,
            "follow_up_questions": follow_ups,
            "query_type": query_type,
            "query_classification": classification,
            "sources_count": len(sources),
            "processing_time": round(elapsed, 2),
            "session_id": session_id
        }

    def _build_context(self, results: List[Dict]) -> str:
        """Build rich context string from search results for the LLM."""
        if not results:
            return "No relevant documentation found."

        context_parts = []
        for i, result in enumerate(results, 1):
            part = (
                f"[Document {i}]\n"
                f"Title: {result.get('title', 'Untitled')}\n"
                f"URL: {result.get('url', '')}\n"
                f"Relevance: {result.get('final_score', 0):.0%}\n"
                f"Content: {result.get('content', '')}\n"
            )

            # Include code blocks if available
            code_blocks = result.get("code_blocks", [])
            if code_blocks:
                part += f"Code Examples:\n```\n{code_blocks[0][:500]}\n```\n"

            context_parts.append(part)

        return "\n" + "=" * 50 + "\n".join(context_parts)

    def _extract_sources(self, results: List[Dict]) -> List[Dict]:
        """Extract source citations from search results."""
        sources = []
        for result in results:
            sources.append({
                "title": result.get("title", "Untitled"),
                "url": result.get("url", ""),
                "relevance": result.get("final_score", 0),
                "snippet": result.get("content", "")[:200] + "..."
            })
        return sources

    def _generate_response(
        self,
        query: str,
        context: str,
        query_type: str,
        history: List[Dict]
    ) -> tuple:
        """
        Generate LLM response with citations and follow-up questions.
        Returns (response_text, follow_up_questions).
        """
        # Build messages list
        messages = [
            {"role": "system", "content": RAG_SYSTEM_PROMPT}
        ]

        # Add conversation history (last few turns)
        for msg in history[-6:]:
            messages.append(msg)

        # Add current query with context
        user_message = (
            f"Query Type: {query_type}\n\n"
            f"User Question: {query}\n\n"
            f"Relevant Documentation Context:\n{context}\n\n"
            f"Instructions:\n"
            f"1. Answer the question based on the documentation context above.\n"
            f"2. Cite sources using [Source: document title] format.\n"
            f"3. At the end, suggest 3 follow-up questions under '## Follow-up Questions'.\n"
            f"4. Format your response with markdown for readability.\n"
        )

        messages.append({"role": "user", "content": user_message})

        try:
            response = self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS
            )

            full_response = response.choices[0].message.content

            # Extract follow-up questions
            follow_ups = self._extract_follow_ups(full_response)

            # Clean main response (remove follow-up section)
            main_response = self._clean_response(full_response)

            return main_response, follow_ups

        except Exception as e:
            logger.error(f"LLM response generation failed: {e}")
            return (
                f"I apologize, but I encountered an error generating a response. "
                f"Please try again. Error: {str(e)}",
                [
                    "What is Automation Anywhere?",
                    "How to create a bot?",
                    "Explain the Control Room"
                ]
            )

    def _extract_follow_ups(self, response: str) -> List[str]:
        """Extract follow-up questions from LLM response."""
        follow_ups = []

        # Look for follow-up section
        markers = ["## Follow-up Questions", "## Follow-up", "**Follow-up"]
        response_lower = response.lower()

        for marker in markers:
            pos = response_lower.find(marker.lower())
            if pos != -1:
                section = response[pos:]
                # Extract numbered or bulleted items
                import re
                items = re.findall(r'[\d\-\*]\s*\.?\s*(.+?)(?:\n|$)', section)
                follow_ups = [
                    item.strip().strip("?") + "?"
                    for item in items
                    if len(item.strip()) > 10
                ][:3]
                break

        if not follow_ups:
            follow_ups = [
                "Can you explain more about this topic?",
                "What are the best practices?",
                "Are there any related features?"
            ]

        return follow_ups

    def _clean_response(self, response: str) -> str:
        """Remove follow-up section from the main response."""
        markers = ["## Follow-up Questions", "## Follow-up", "**Follow-up"]

        for marker in markers:
            pos = response.lower().find(marker.lower())
            if pos != -1:
                return response[:pos].strip()

        return response.strip()

    def _update_history(self, session_id: str, query: str, response: str):
        """Update conversation history for a session."""
        if session_id not in self.conversation_history:
            self.conversation_history[session_id] = []

        self.conversation_history[session_id].append(
            {"role": "user", "content": query}
        )
        self.conversation_history[session_id].append(
            {"role": "assistant", "content": response}
        )

        # Trim history
        if len(self.conversation_history[session_id]) > self.max_history * 2:
            self.conversation_history[session_id] = \
                self.conversation_history[session_id][-self.max_history * 2:]

    def clear_history(self, session_id: str = "default"):
        """Clear conversation history for a session."""
        self.conversation_history.pop(session_id, None)

    def get_suggested_prompts(self) -> List[str]:
        """Return suggested starter prompts for the chat interface."""
        return [
            "What is Automation Anywhere and what can it do?",
            "How do I create my first bot?",
            "Explain the Control Room architecture",
            "How to handle errors in bots?",
            "What is IQ Bot and how does it work?",
            "How to deploy bots to production?",
            "Best practices for credential management",
            "How to automate Excel operations?"
        ]


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
rag_assistant = RAGChatAssistant()
