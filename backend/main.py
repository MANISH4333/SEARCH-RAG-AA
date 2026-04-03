"""
AI Documentation Intelligence Platform - FastAPI Backend
Main application entry point with all API endpoints.
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import shutil
import uuid

from config import DATA_DIR, UPLOADS_DIR
from scraper import DocumentationScraper, _create_sample_data
from search_engine import search_engine
from query_classifier import query_classifier
from insights_engine import insights_engine
from rag_chat import rag_assistant
from analytics_tracker import analytics_tracker
from pdf_parser import PDFParser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Pydantic Models
# ──────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=10, ge=1, le=50)
    semantic_weight: float = Field(default=0.6, ge=0, le=1)
    keyword_weight: float = Field(default=0.4, ge=0, le=1)

class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    session_id: str = Field(default="default")
    top_k: int = Field(default=5, ge=1, le=20)

class FeedbackRequest(BaseModel):
    query: str
    response: str = ""
    rating: str = Field(..., pattern="^(up|down)$")

class ClickTrackRequest(BaseModel):
    doc_title: str
    doc_url: str


# ──────────────────────────────────────────────
# Application Lifespan (startup/shutdown)
# ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize search engine and data on startup."""
    logger.info("🚀 Starting AI Documentation Intelligence Platform...")

    # Ensure data directory exists
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Load or create sample data
    from config import DOCS_FILE
    if not DOCS_FILE.exists():
        logger.info("No documentation data found. Creating sample data...")
        _create_sample_data()

    # Initialize search engine
    logger.info("Initializing hybrid search engine...")
    search_engine.initialize()
    logger.info(f"Search engine ready with {search_engine.get_document_count()} documents")

    logger.info("✅ Platform ready!")
    yield
    logger.info("Shutting down platform...")


# ──────────────────────────────────────────────
# FastAPI App
# ──────────────────────────────────────────────

app = FastAPI(
    title="AI Documentation Intelligence Platform",
    description="A smart AI assistant for Automation Anywhere documentation",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────
# API Endpoints
# ──────────────────────────────────────────────

@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "online",
        "service": "AI Documentation Intelligence Platform",
        "documents_indexed": search_engine.get_document_count()
    }


@app.post("/search")
async def search(request: SearchRequest):
    """
    Hybrid search endpoint.
    Combines BM25 keyword search with FAISS semantic search.
    Returns results with scores and explanations.
    """
    try:
        # Classify query
        classification = query_classifier.classify(request.query)

        # Execute hybrid search
        results = search_engine.hybrid_search(
            query=request.query,
            top_k=request.top_k,
            semantic_weight=request.semantic_weight,
            keyword_weight=request.keyword_weight
        )

        # Track analytics
        analytics_tracker.track_search(
            query=request.query,
            results_count=len(results),
            query_type=classification["category"]
        )

        return {
            "query": request.query,
            "query_classification": classification,
            "results": results,
            "total_results": len(results),
            "search_params": {
                "semantic_weight": request.semantic_weight,
                "keyword_weight": request.keyword_weight,
                "top_k": request.top_k
            }
        }

    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/insights")
async def get_insights(request: SearchRequest):
    """
    AI Insights endpoint.
    Generates smart summary, steps, key concepts,
    related queries, and confidence score.
    """
    try:
        # Classify & search
        classification = query_classifier.classify(request.query)
        results = search_engine.hybrid_search(request.query, top_k=5)

        # Generate insights
        insights = insights_engine.generate_insights(
            query=request.query,
            search_results=results,
            query_type=classification["category"]
        )

        # Track analytics
        analytics_tracker.track_search(
            query=request.query,
            results_count=len(results),
            query_type=classification["category"]
        )

        return {
            "query": request.query,
            "query_classification": classification,
            "insights": insights,
            "top_sources": results[:3]
        }

    except Exception as e:
        logger.error(f"Insights error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat")
async def chat(request: ChatRequest):
    """
    RAG Chat endpoint.
    Retrieves relevant docs and generates contextual answers
    with citations and follow-up suggestions.
    """
    try:
        response = rag_assistant.chat(
            query=request.query,
            session_id=request.session_id,
            top_k=request.top_k
        )

        # Track analytics
        analytics_tracker.track_search(
            query=request.query,
            results_count=response["sources_count"],
            query_type=response["query_type"],
            session_id=request.session_id
        )

        return response

    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/chat/suggestions")
async def chat_suggestions():
    """Get suggested prompts for the chat interface."""
    return {
        "suggestions": rag_assistant.get_suggested_prompts()
    }


@app.delete("/chat/history/{session_id}")
async def clear_chat_history(session_id: str):
    """Clear chat history for a session."""
    rag_assistant.clear_history(session_id)
    return {"status": "cleared", "session_id": session_id}


@app.get("/analytics")
async def get_analytics():
    """
    Analytics dashboard endpoint.
    Returns comprehensive analytics data including
    search metrics, top queries, failed queries,
    topic heatmap, and trending topics.
    """
    try:
        data = analytics_tracker.get_dashboard_data()
        return data
    except Exception as e:
        logger.error(f"Analytics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analytics/click")
async def track_click(request: ClickTrackRequest):
    """Track document click for analytics."""
    analytics_tracker.track_click(request.doc_title, request.doc_url)
    return {"status": "tracked"}


@app.post("/analytics/feedback")
async def track_feedback(request: FeedbackRequest):
    """Track user feedback (thumbs up/down)."""
    analytics_tracker.track_feedback(
        query=request.query,
        response=request.response,
        rating=request.rating
    )
    return {"status": "recorded", "rating": request.rating}


@app.post("/voice/transcribe")
async def voice_transcribe():
    """
    Voice transcription endpoint placeholder.
    Actual speech-to-text is handled client-side via Web Speech API.
    This endpoint processes the transcribed text through search.
    """
    return {
        "message": "Voice transcription is handled client-side via Web Speech API",
        "supported": True
    }


@app.post("/scrape")
async def trigger_scrape(max_pages: int = Query(default=50, ge=1, le=500)):
    """
    Trigger documentation scraping.
    This is an admin endpoint for refreshing documentation data.
    """
    try:
        scraper = DocumentationScraper()
        chunks = scraper.scrape()
        if chunks:
            scraper.save(chunks)
            # Reinitialize search engine with new data
            search_engine.initialize()
            return {
                "status": "completed",
                "chunks_created": len(chunks),
                "pages_scraped": len(scraper.visited_urls)
            }
        else:
            return {"status": "no_data", "message": "No content extracted"}
    except Exception as e:
        logger.error(f"Scrape error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats():
    """Get system statistics."""
    return {
        "documents_indexed": search_engine.get_document_count(),
        "search_engine_ready": search_engine._is_initialized,
        "total_searches": analytics_tracker.data["total_searches"]
    }

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    """Upload a PDF, extract and chunk text, and dynamically add to search index."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
        
    try:
        # Save file to uploads folder
        file_path = UPLOADS_DIR / file.filename
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Parse PDF
        parser = PDFParser()
        new_chunks = parser.process_pdf(str(file_path), url=f"upload://{file.filename}")
        
        if not new_chunks:
            return {"status": "error", "message": "Could not extract text from PDF"}
            
        # Add to search engine
        search_engine.add_documents(new_chunks)
        
        # Track metric internally
        # We index how many chunks were added
        
        return {
            "status": "success",
            "message": f"Successfully indexed '{file.filename}'",
            "chunks_added": len(new_chunks),
            "total_documents_now": search_engine.get_document_count(),
            "filename": file.filename
        }
    except Exception as e:
        logger.error(f"Error processing upload: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")

# ──────────────────────────────────────────────
# Run with: uvicorn main:app --reload --port 8000
# ──────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=7000,
        reload=True,
        log_level="info"
    )
