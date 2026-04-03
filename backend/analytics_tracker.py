"""
Analytics Tracker Module
Tracks search queries, failed queries, popular topics,
and provides analytics data for the dashboard.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import Counter, defaultdict
from pathlib import Path

from config import ANALYTICS_FILE, DATA_DIR

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AnalyticsTracker:
    """
    Tracks and analyzes user search behavior, query patterns,
    and documentation coverage gaps.
    """

    def __init__(self):
        self.data = {
            "total_searches": 0,
            "queries": [],           # List of {query, timestamp, results_count, type}
            "failed_queries": [],     # Queries with 0 results
            "clicked_docs": [],       # {doc_title, doc_url, timestamp}
            "feedback": [],           # {query, response, rating, timestamp}
            "sessions": defaultdict(int),  # session_id -> query_count
        }
        self._load()

    def _load(self):
        """Load analytics data from disk."""
        if ANALYTICS_FILE.exists():
            try:
                with open(ANALYTICS_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    self.data.update(saved)
                    # Re-create defaultdict
                    if "sessions" in saved:
                        self.data["sessions"] = defaultdict(int, saved["sessions"])
                logger.info("Analytics data loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load analytics: {e}")

    def _save(self):
        """Persist analytics data to disk."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            save_data = {**self.data}
            save_data["sessions"] = dict(save_data["sessions"])
            with open(ANALYTICS_FILE, "w", encoding="utf-8") as f:
                json.dump(save_data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save analytics: {e}")

    def track_search(
        self,
        query: str,
        results_count: int,
        query_type: str = "informational",
        session_id: str = "default"
    ):
        """Track a search query."""
        self.data["total_searches"] += 1
        self.data["queries"].append({
            "query": query,
            "timestamp": datetime.now().isoformat(),
            "results_count": results_count,
            "type": query_type
        })
        self.data["sessions"][session_id] += 1

        # Track failed queries
        if results_count == 0:
            self.data["failed_queries"].append({
                "query": query,
                "timestamp": datetime.now().isoformat(),
                "type": query_type
            })

        # Keep only last 1000 queries
        if len(self.data["queries"]) > 1000:
            self.data["queries"] = self.data["queries"][-1000:]

        self._save()

    def track_click(self, doc_title: str, doc_url: str):
        """Track when a user clicks on a document."""
        self.data["clicked_docs"].append({
            "doc_title": doc_title,
            "doc_url": doc_url,
            "timestamp": datetime.now().isoformat()
        })
        self._save()

    def track_feedback(
        self, query: str, response: str, rating: str
    ):
        """Track user feedback (thumbs up/down)."""
        self.data["feedback"].append({
            "query": query,
            "response": response[:200],
            "rating": rating,  # "up" or "down"
            "timestamp": datetime.now().isoformat()
        })
        self._save()

    def get_dashboard_data(self) -> Dict:
        """
        Get comprehensive analytics data for the dashboard.
        """
        queries = self.data["queries"]
        failed = self.data["failed_queries"]
        clicked = self.data["clicked_docs"]
        feedback = self.data["feedback"]

        # ── Top Queries ──
        query_counter = Counter(q["query"].lower() for q in queries)
        top_queries = [
            {"query": q, "count": c}
            for q, c in query_counter.most_common(10)
        ]

        # ── Query Types Distribution ──
        type_counter = Counter(q.get("type", "informational") for q in queries)
        query_types = dict(type_counter)

        # ── Failed Queries ──
        failed_counter = Counter(q["query"].lower() for q in failed)
        top_failed = [
            {"query": q, "count": c}
            for q, c in failed_counter.most_common(10)
        ]

        # ── Most Clicked Documents ──
        doc_counter = Counter(d["doc_title"] for d in clicked)
        top_docs = [
            {"title": t, "clicks": c}
            for t, c in doc_counter.most_common(10)
        ]

        # ── Search Volume Over Time (last 7 days) ──
        now = datetime.now()
        daily_counts = defaultdict(int)
        for q in queries:
            try:
                dt = datetime.fromisoformat(q["timestamp"])
                day = dt.strftime("%Y-%m-%d")
                daily_counts[day] += 1
            except:
                pass

        # Fill in missing days
        search_timeline = []
        for i in range(6, -1, -1):
            day = (now - timedelta(days=i)).strftime("%Y-%m-%d")
            search_timeline.append({
                "date": day,
                "count": daily_counts.get(day, 0)
            })

        # ── Feedback Stats ──
        up_count = sum(1 for f in feedback if f["rating"] == "up")
        down_count = sum(1 for f in feedback if f["rating"] == "down")

        # ── Topic Heatmap (common terms) ──
        all_terms = []
        for q in queries:
            words = q["query"].lower().split()
            all_terms.extend([w for w in words if len(w) > 3])
        term_counter = Counter(all_terms)
        topic_heatmap = [
            {"topic": t, "count": c}
            for t, c in term_counter.most_common(20)
        ]

        # ── Trending (last 24h vs previous 24h) ──
        recent_queries = [
            q for q in queries
            if self._is_recent(q.get("timestamp", ""), hours=24)
        ]
        older_queries = [
            q for q in queries
            if self._is_recent(q.get("timestamp", ""), hours=48)
            and not self._is_recent(q.get("timestamp", ""), hours=24)
        ]
        recent_terms = Counter(
            w for q in recent_queries
            for w in q["query"].lower().split() if len(w) > 3
        )
        trending = [
            {"topic": t, "count": c, "status": "trending"}
            for t, c in recent_terms.most_common(5)
        ]

        return {
            "total_searches": self.data["total_searches"],
            "total_failed": len(failed),
            "total_sessions": len(self.data["sessions"]),
            "feedback_positive": up_count,
            "feedback_negative": down_count,
            "top_queries": top_queries,
            "query_types": query_types,
            "failed_queries": top_failed,
            "most_clicked_docs": top_docs,
            "search_timeline": search_timeline,
            "topic_heatmap": topic_heatmap,
            "trending_topics": trending,
            "missing_documentation": self._suggest_missing_docs(top_failed)
        }

    def _is_recent(self, timestamp_str: str, hours: int = 24) -> bool:
        """Check if a timestamp is within the last N hours."""
        try:
            dt = datetime.fromisoformat(timestamp_str)
            return (datetime.now() - dt) < timedelta(hours=hours)
        except:
            return False

    def _suggest_missing_docs(self, failed_queries: List[Dict]) -> List[str]:
        """
        Analyze failed queries to suggest missing documentation topics.
        """
        if not failed_queries:
            return ["All queries are being answered successfully"]

        suggestions = []
        for fq in failed_queries[:5]:
            query = fq["query"]
            suggestions.append(
                f"Consider adding documentation about: '{query}' "
                f"({fq['count']} failed searches)"
            )

        return suggestions


# ──────────────────────────────────────────────
# Singleton instance
# ──────────────────────────────────────────────
analytics_tracker = AnalyticsTracker()
