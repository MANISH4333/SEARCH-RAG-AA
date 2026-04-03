"""
Hybrid Search Engine Module
Implements BM25 keyword search, FAISS semantic search,
and hybrid scoring: final_score = 0.6 * semantic + 0.4 * keyword
"""

import json
import logging
import numpy as np
from typing import List, Dict, Tuple, Optional
from pathlib import Path

from rank_bm25 import BM25Okapi
import faiss

from config import (
    SEMANTIC_WEIGHT, KEYWORD_WEIGHT, TOP_K_RESULTS,
    EMBEDDING_MODEL, EMBEDDING_DIM,
    DOCS_FILE, FAISS_INDEX_FILE, EMBEDDINGS_FILE, DATA_DIR
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Lazy-load sentence-transformers (heavy import)
# ──────────────────────────────────────────────
_model = None

def _get_embedding_model():
    """Lazily load the sentence-transformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
        _model = SentenceTransformer(EMBEDDING_MODEL)
        logger.info("Embedding model loaded successfully")
    return _model


class SearchEngine:
    """
    Hybrid search engine combining BM25 keyword search
    with FAISS semantic vector search.
    """

    def __init__(self):
        self.documents: List[Dict] = []
        self.bm25: Optional[BM25Okapi] = None
        self.faiss_index: Optional[faiss.IndexFlatIP] = None
        self.embeddings: Optional[np.ndarray] = None
        self._is_initialized = False

    def initialize(self, documents: Optional[List[Dict]] = None):
        """
        Initialize the search engine with documents.
        Builds BM25 index and FAISS semantic index.
        """
        # Load documents
        if documents:
            self.documents = documents
        elif DOCS_FILE.exists():
            with open(DOCS_FILE, "r", encoding="utf-8") as f:
                self.documents = json.load(f)
        else:
            logger.warning("No documents found. Search will return empty results.")
            self._is_initialized = True
            return

        if not self.documents:
            logger.warning("Empty document list.")
            self._is_initialized = True
            return

        logger.info(f"Initializing search engine with {len(self.documents)} documents")

        # Build BM25 index
        self._build_bm25_index()

        # Build or load FAISS index
        if FAISS_INDEX_FILE.exists() and EMBEDDINGS_FILE.exists():
            self._load_faiss_index()
        else:
            self._build_faiss_index()

        self._is_initialized = True
        logger.info("Search engine initialized successfully")

    def add_documents(self, new_docs: List[Dict]):
        """Dynamically add new documents into the active index."""
        if not new_docs:
            return
            
        logger.info(f"Adding {len(new_docs)} new documents to existing index")
        
        # 1. Append to self.documents list
        self.documents.extend(new_docs)
        
        # 2. Re-build BM25 (BM25Okapi doesn't support live appending, must rebuild)
        self._build_bm25_index()
        
        # 3. Append to FAISS index dynamically
        if self._is_initialized and self.faiss_index is not None:
            model = _get_embedding_model()
            texts = [
                f"{doc.get('title', '')} {doc.get('content', '')}"
                for doc in new_docs
            ]
            new_embeddings = model.encode(
                texts,
                show_progress_bar=False,
                batch_size=32,
                normalize_embeddings=True
            )
            
            # Add to FAISS index (in-memory)
            self.faiss_index.add(new_embeddings.astype(np.float32))
            
            # Combine embeddings
            if self.embeddings is not None:
                self.embeddings = np.vstack([self.embeddings, new_embeddings])
            else:
                self.embeddings = new_embeddings
                
            # Optional: save the updated index to disk immediately
            faiss.write_index(self.faiss_index, str(FAISS_INDEX_FILE))
            np.save(str(EMBEDDINGS_FILE), self.embeddings)
            
            # Also save updated JSON documents
            with open(DOCS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.documents, f, indent=2)
                
            logger.info("Successfully added documents and updated index")
        elif not self._is_initialized:
            # First time init
            self.initialize()

    def _build_bm25_index(self):
        """Build BM25 index from document content."""
        tokenized_docs = []
        for doc in self.documents:
            # Combine title and content for better matching
            text = f"{doc.get('title', '')} {doc.get('content', '')}"
            tokens = text.lower().split()
            tokenized_docs.append(tokens)

        self.bm25 = BM25Okapi(tokenized_docs)
        logger.info(f"BM25 index built with {len(tokenized_docs)} documents")

    def _build_faiss_index(self):
        """Build FAISS index by generating embeddings for all documents."""
        model = _get_embedding_model()

        # Generate embeddings for all document content
        texts = [
            f"{doc.get('title', '')} {doc.get('content', '')}"
            for doc in self.documents
        ]

        logger.info(f"Generating embeddings for {len(texts)} documents...")
        self.embeddings = model.encode(
            texts,
            show_progress_bar=True,
            batch_size=32,
            normalize_embeddings=True  # Normalize for cosine similarity
        )

        # Build FAISS index (Inner Product = cosine similarity for normalized vectors)
        self.faiss_index = faiss.IndexFlatIP(EMBEDDING_DIM)
        self.faiss_index.add(self.embeddings.astype(np.float32))

        # Save index and embeddings
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.faiss_index, str(FAISS_INDEX_FILE))
        np.save(str(EMBEDDINGS_FILE), self.embeddings)

        logger.info(f"FAISS index built and saved ({self.faiss_index.ntotal} vectors)")

    def _load_faiss_index(self):
        """Load pre-built FAISS index and embeddings."""
        self.faiss_index = faiss.read_index(str(FAISS_INDEX_FILE))
        self.embeddings = np.load(str(EMBEDDINGS_FILE))
        logger.info(f"Loaded FAISS index ({self.faiss_index.ntotal} vectors)")

    def bm25_search(self, query: str, top_k: int = TOP_K_RESULTS) -> List[Tuple[int, float]]:
        """
        BM25 keyword search.
        Returns list of (doc_index, score) tuples.
        """
        if not self.bm25:
            return []

        tokens = query.lower().split()
        scores = self.bm25.get_scores(tokens)

        # Get top-k indices sorted by score
        top_indices = np.argsort(scores)[::-1][:top_k]
        results = [(int(idx), float(scores[idx])) for idx in top_indices if scores[idx] > 0]

        return results

    def semantic_search(self, query: str, top_k: int = TOP_K_RESULTS) -> List[Tuple[int, float]]:
        """
        FAISS semantic search using embeddings.
        Returns list of (doc_index, score) tuples.
        """
        if self.faiss_index is None or self.faiss_index.ntotal == 0:
            return []

        model = _get_embedding_model()

        # Generate query embedding
        query_embedding = model.encode(
            [query],
            normalize_embeddings=True
        ).astype(np.float32)

        # Search FAISS index
        scores, indices = self.faiss_index.search(query_embedding, top_k)

        results = [
            (int(idx), float(score))
            for idx, score in zip(indices[0], scores[0])
            if idx >= 0 and score > 0
        ]

        return results

    def hybrid_search(
        self,
        query: str,
        top_k: int = TOP_K_RESULTS,
        semantic_weight: float = SEMANTIC_WEIGHT,
        keyword_weight: float = KEYWORD_WEIGHT
    ) -> List[Dict]:
        """
        Hybrid search combining BM25 and semantic search.
        final_score = semantic_weight * semantic + keyword_weight * keyword

        Returns list of result dicts with scores and explanations.
        """
        if not self._is_initialized:
            return []

        # Get individual search results
        bm25_results = self.bm25_search(query, top_k * 2)
        semantic_results = self.semantic_search(query, top_k * 2)

        # Normalize scores to [0, 1] range
        bm25_scores = self._normalize_scores(bm25_results)
        semantic_scores = self._normalize_scores(semantic_results)

        # Combine scores using hybrid formula
        all_indices = set()
        for idx, _ in bm25_results:
            all_indices.add(idx)
        for idx, _ in semantic_results:
            all_indices.add(idx)

        combined_results = []
        for idx in all_indices:
            kw_score = bm25_scores.get(idx, 0.0)
            sem_score = semantic_scores.get(idx, 0.0)

            # Hybrid scoring formula
            final_score = (semantic_weight * sem_score) + (keyword_weight * kw_score)

            # Generate explanation
            explanation = self._generate_explanation(kw_score, sem_score, final_score)

            doc = self.documents[idx]
            combined_results.append({
                "id": doc.get("id", str(idx)),
                "title": doc.get("title", "Untitled"),
                "content": doc.get("content", ""),
                "url": doc.get("url", ""),
                "headings": doc.get("headings", []),
                "code_blocks": doc.get("code_blocks", []),
                "keyword_score": round(kw_score, 4),
                "semantic_score": round(sem_score, 4),
                "final_score": round(final_score, 4),
                "explanation": explanation
            })

        # Sort by final score descending
        combined_results.sort(key=lambda x: x["final_score"], reverse=True)

        return combined_results[:top_k]

    def _normalize_scores(self, results: List[Tuple[int, float]]) -> Dict[int, float]:
        """Normalize scores to [0, 1] range using min-max normalization."""
        if not results:
            return {}

        scores = [s for _, s in results]
        min_s = min(scores)
        max_s = max(scores)
        range_s = max_s - min_s if max_s != min_s else 1.0

        return {
            idx: (score - min_s) / range_s
            for idx, score in results
        }

    def _generate_explanation(
        self, kw_score: float, sem_score: float, final_score: float
    ) -> str:
        """Generate human-readable explanation for search ranking."""
        parts = []

        if sem_score > 0.7 and kw_score > 0.7:
            parts.append("Ranked high due to strong keyword match AND semantic similarity")
        elif sem_score > 0.7:
            parts.append("Ranked high due to strong semantic similarity to your query")
        elif kw_score > 0.7:
            parts.append("Ranked high due to strong keyword match")
        elif sem_score > 0.4:
            parts.append("Moderate semantic relevance to your query")
        elif kw_score > 0.4:
            parts.append("Moderate keyword overlap with your query")
        else:
            parts.append("Partial match based on combined scoring")

        parts.append(
            f"(Keyword: {kw_score:.0%}, Semantic: {sem_score:.0%}, "
            f"Combined: {final_score:.0%})"
        )

        return " ".join(parts)

    def get_document_count(self) -> int:
        """Return total number of indexed documents."""
        return len(self.documents)


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
search_engine = SearchEngine()
