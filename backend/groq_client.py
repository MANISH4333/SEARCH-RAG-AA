"""
Groq API Client Module
Provides a client for making requests to the Groq API.
"""

import logging
from typing import Dict, Any, Optional

from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL, MAX_TOKENS, TEMPERATURE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GroqClient:
    """
    Client for making requests to the Groq API.
    """

    def __init__(self):
        self.api_key = GROQ_API_KEY
        self.client = Groq(api_key=self.api_key)
        self.model = GROQ_MODEL

    def chat_completion(
        self,
        messages: list,
        model: Optional[str] = None,
        temperature: float = TEMPERATURE,
        max_tokens: int = MAX_TOKENS
    ) -> Dict[str, Any]:
        """
        Make a chat completion request to the Groq API.
        
        Args:
            messages: List of message dictionaries
            model: Model to use for completion (defaults to GROQ_MODEL)
            temperature: Temperature for sampling
            max_tokens: Maximum tokens to generate
            
        Returns:
            API response dictionary
        """
        try:
            response = self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            return {
                "choices": [
                    {
                        "message": {
                            "content": choice.message.content
                        }
                    }
                    for choice in response.choices
                ]
            }
            
        except Exception as e:
            logger.error(f"Groq API request failed: {e}")
            raise Exception(f"Groq API error: {str(e)}")


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
groq_client = GroqClient()