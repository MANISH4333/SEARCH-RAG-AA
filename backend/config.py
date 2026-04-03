"""
Configuration module for the AI Documentation Intelligence Platform.
Centralizes all settings, API keys, and constants.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ──────────────────────────────────────────────
# PATHS
# ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DOCS_FILE = DATA_DIR / "docs.json"
ANALYTICS_FILE = DATA_DIR / "analytics.json"
FAISS_INDEX_FILE = DATA_DIR / "faiss_index.bin"
EMBEDDINGS_FILE = DATA_DIR / "embeddings.npy"

# Ensure data directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# ──────────────────────────────────────────────
# API KEYS
# ──────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# ──────────────────────────────────────────────
# LLM SETTINGS
# ──────────────────────────────────────────────
GROQ_MODEL = "llama-3.3-70b-versatile"
MAX_TOKENS = 2048
TEMPERATURE = 0.3

# ──────────────────────────────────────────────
# SEARCH SETTINGS
# ──────────────────────────────────────────────
SEMANTIC_WEIGHT = 0.6
KEYWORD_WEIGHT = 0.4
TOP_K_RESULTS = 10
CHUNK_SIZE_MIN = 200  # words
CHUNK_SIZE_MAX = 400  # words

# ──────────────────────────────────────────────
# EMBEDDING MODEL
# ──────────────────────────────────────────────
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

# ──────────────────────────────────────────────
# SCRAPER SETTINGS
# ──────────────────────────────────────────────
BASE_URL = "https://docs.automationanywhere.com"
MAX_PAGES = 150  # Limit for initial scrape
SCRAPE_DELAY = 0.5  # seconds between requests

# ──────────────────────────────────────────────
# RAG SYSTEM PROMPT
# ──────────────────────────────────────────────
RAG_SYSTEM_PROMPT = """You are an expert AI assistant for Automation Anywhere documentation. Your role is to help users understand, implement, and troubleshoot Automation Anywhere products and features.

## Core Responsibilities:
1. **Accurate Answers**: Always base your answers on the provided documentation context. Never fabricate information.
2. **Citations**: Reference specific documentation sections when answering. Use [Source: title] format.
3. **Structured Responses**: Format your answers with clear headings, bullet points, and code blocks when appropriate.
4. **Actionable Guidance**: Provide step-by-step instructions when users ask "how to" questions.
5. **Transparency**: If the documentation doesn't contain enough information to fully answer a question, clearly state what you know and what's missing.

## Response Format:
- Start with a concise summary (1-2 sentences)
- Provide detailed explanation with documentation references
- Include code examples or configuration snippets when relevant
- End with related topics or follow-up suggestions

## Tone:
- Professional but approachable
- Technical but clear
- Confident when documentation supports the answer
- Honest when information is limited

## Important Rules:
- NEVER make up features or capabilities not mentioned in the documentation
- ALWAYS cite your sources from the provided context
- When multiple approaches exist, present them all with pros/cons
- For troubleshooting queries, provide systematic debugging steps
- Suggest related documentation topics the user might find helpful"""

# ──────────────────────────────────────────────
# QUERY CLASSIFICATION PATTERNS
# ──────────────────────────────────────────────
QUERY_PATTERNS = {
    "procedural": [
        "how to", "how do", "steps to", "guide", "tutorial",
        "setup", "configure", "install", "create", "build",
        "deploy", "implement", "integrate", "migrate", "set up"
    ],
    "troubleshooting": [
        "error", "fail", "issue", "problem", "not working",
        "broken", "fix", "debug", "troubleshoot", "crash",
        "timeout", "exception", "cannot", "unable", "wrong"
    ],
    "informational": [
        "what is", "what are", "explain", "define", "describe",
        "overview", "difference", "compare", "meaning", "purpose",
        "why", "when", "which", "types of", "features"
    ]
}
