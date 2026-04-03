# DocIntel AI — Automation Anywhere Intelligence Platform

A smart AI-powered documentation search and assistant platform for Automation Anywhere, featuring hybrid search, RAG-based chat, analytics, voice input, and document upload capabilities.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 🚀 Features

### Smart Search
- **Hybrid Search Engine**: Combines BM25 keyword search with FAISS semantic search
- **Query Classification**: Automatically categorizes queries (informational, procedural, troubleshooting)
- **Weighted Results**: Configurable semantic/keyword weight balance

### AI Assistant (RAG Chat)
- **Retrieval-Augmented Generation**: Uses Groq LLM with documentation context
- **Citations & Sources**: Every answer includes referenced documentation
- **Conversation History**: Maintains context across multiple turns
- **Follow-up Suggestions**: AI-generated related questions

### AI Insights Engine
- **Smart Summaries**: Generates comprehensive answers with key concepts
- **Step-by-Step Guides**: Extracts procedural information
- **Related Queries**: Suggests follow-up topics
- **Confidence Scoring**: Indicates answer reliability

### Voice AI
- **Speech-to-Text**: Natural voice input via Web Speech API
- **Text-to-Speech**: Read responses aloud
- **Voice Search**: Search documentation hands-free

### Document Hub
- **PDF Upload**: Upload and index custom PDF documents
- **Dynamic Indexing**: Documents are immediately searchable
- **Chat with Docs**: Ask questions about uploaded documents

### Analytics Dashboard
- **Search Metrics**: Total searches, sessions, failed queries
- **Query Analysis**: Top queries, query types distribution
- **Topic Heatmap**: Documentation coverage analysis
- **Trending Topics**: Popular search trends
- **User Feedback**: Thumbs up/down tracking

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (HTML/CSS/JS)                       │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │   Search    │ │    Chat     │ │  Analytics  │ │   Voice     │   │
│  │   Page      │ │    Page     │ │   Dashboard │ │    Page     │   │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                   │
│  │  Insights   │ │   Upload    │ │    About    │                   │
│  │   Page      │ │    Page     │ │    Page     │                   │
│  └─────────────┘ └─────────────┘ └─────────────┘                   │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ REST API (JSON)
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      BACKEND (FastAPI + Python)                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                     API Endpoints                            │   │
│  │  /search    /chat    /insights    /analytics    /upload     │   │
│  └─────────────────────────────────────────────────────────────┘   │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │   Search    │ │    RAG      │ │  Analytics  │ │    PDF      │   │
│  │   Engine    │ │  Assistant  │ │   Tracker   │ │   Parser    │   │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                   │
│  │   Query     │ │  Insights   │ │  Scraper    │                   │
│  │  Classifier │ │   Engine    │ │ (Optional)  │                   │
│  └─────────────┘ └─────────────┘ └─────────────┘                   │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         AI & DATA LAYER                              │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │    Groq     │ │    FAISS    │ │    BM25     │ │   Sentence   │   │
│  │    LLM      │ │  (Semantic) │ │  (Keyword)  │ │ Transformers │   │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Backend Components

| Component | Description |
|-----------|-------------|
| `main.py` | FastAPI application with all API endpoints |
| `search_engine.py` | Hybrid search combining BM25 + FAISS |
| `rag_chat.py` | RAG-based chat assistant with Groq LLM |
| `query_classifier.py` | ML-based query classification |
| `insights_engine.py` | AI-powered insights generation |
| `analytics_tracker.py` | Search analytics and metrics |
| `pdf_parser.py` | PDF upload and text extraction |
| `scraper.py` | Documentation scraper (optional) |
| `config.py` | Configuration and paths |

### Frontend Components

| File | Description |
|------|-------------|
| `index.html` | Main HTML structure with all pages |
| `css/styles.css` | Complete styling with dark/light themes |
| `js/app.js` | Core application logic and navigation |
| `js/search.js` | Search functionality and results |
| `js/chat.js` | RAG chat interface |
| `js/analytics.js` | Analytics dashboard with Chart.js |
| `js/voice.js` | Voice input/output functionality |
| `js/upload.js` | PDF upload and document chat |

## 📋 Prerequisites

- **Python 3.10+** (for backend)
- **Node.js** (optional, for serving frontend)
- **Groq API Key** (get free key from [Groq Console](https://console.groq.com))

## 🔧 Installation

### 1. Clone the Repository

```bash
git clone https://github.com/MANISH4333/SEARCH-RAG-AA.git
cd SEARCH-RAG-AA
```

### 2. Set Up Backend

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure API Key

Create a `.env` file in the root directory with your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Get a free API key from [Groq Console](https://console.groq.com/keys).

### 4. Run the Application

#### Option A: Run Backend Only (Frontend served by FastAPI)

```bash
# From the backend directory
cd backend
uvicorn main:app --reload --port 7000
```

Then open `http://localhost:7000` in your browser.

#### Option B: Run Frontend and Backend Separately

**Terminal 1 - Backend:**
```bash
cd backend
uvicorn main:app --reload --port 7000
```

**Terminal 2 - Frontend:**
```bash
# Using Python's built-in server
cd frontend
python -m http.server 3000

# Or using Node.js (if installed)
cd frontend
npx serve .
```

Then open `http://localhost:3000` in your browser.

## 🎯 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| POST | `/search` | Hybrid search |
| POST | `/insights` | AI insights generation |
| POST | `/chat` | RAG chat assistant |
| GET | `/chat/suggestions` | Get chat suggestions |
| DELETE | `/chat/history/{session_id}` | Clear chat history |
| GET | `/analytics` | Get analytics dashboard |
| POST | `/analytics/click` | Track document click |
| POST | `/analytics/feedback` | Track user feedback |
| POST | `/upload` | Upload PDF document |
| POST | `/scrape` | Trigger documentation scrape |
| GET | `/stats` | Get system statistics |

## 📊 Usage Examples

### Search Documentation

```bash
curl -X POST "http://localhost:7000/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "How to create a bot", "top_k": 10}'
```

### Chat with AI Assistant

```bash
curl -X POST "http://localhost:7000/chat" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Automation Anywhere?", "session_id": "user123"}'
```

### Get AI Insights

```bash
curl -X POST "http://localhost:7000/insights" \
  -H "Content-Type: application/json" \
  -d '{"query": "Error handling best practices"}'
```

### Upload PDF Document

```bash
curl -X POST "http://localhost:7000/upload" \
  -F "file=@/path/to/your/document.pdf"
```

## 🛠️ Technology Stack

### Backend
- **FastAPI** - Modern Python web framework
- **Uvicorn** - ASGI server
- **FAISS** - Semantic search (Facebook AI Similarity Search)
- **BM25** - Keyword search (Rank-BM25)
- **Sentence Transformers** - Text embeddings
- **Groq** - Fast LLM inference
- **PyMuPDF** - PDF parsing
- **BeautifulSoup** - Web scraping

### Frontend
- **HTML5/CSS3** - Modern semantic markup
- **Vanilla JavaScript** - No framework dependencies
- **Chart.js** - Analytics visualizations
- **Marked.js** - Markdown rendering
- **Web Speech API** - Voice input/output

## 📁 Project Structure

```
SEARCH-RAG-AA/
├── README.md
├── .env
├── .gitignore
├── backend/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration
│   ├── search_engine.py     # Hybrid search engine
│   ├── rag_chat.py          # RAG chat assistant
│   ├── query_classifier.py  # Query classification
│   ├── insights_engine.py   # AI insights
│   ├── analytics_tracker.py # Analytics tracking
│   ├── pdf_parser.py        # PDF processing
│   ├── scraper.py           # Documentation scraper
│   ├── requirements.txt     # Python dependencies
│   ├── .python-version      # Python version spec
│   └── data/                # Data storage directory
└── frontend/
    ├── index.html           # Main HTML file
    ├── css/
    │   └── styles.css       # All styles
    └── js/
        ├── app.js           # Core application
        ├── search.js        # Search functionality
        ├── chat.js          # Chat interface
        ├── analytics.js     # Analytics dashboard
        ├── voice.js         # Voice features
        └── upload.js        # Document upload
```

## 🔒 Security Notes

- **API Keys**: Never commit your `.env` file. Add it to `.gitignore`.
- **CORS**: The backend allows all origins by default. Restrict in production.
- **File Uploads**: PDF uploads are stored locally. Implement proper validation for production.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License.

## 🙏 Acknowledgments

- [Automation Anywhere](https://www.automationanywhere.com/) for documentation
- [Groq](https://groq.com/) for fast LLM inference
- [Facebook FAISS](https://github.com/facebookresearch/faiss) for semantic search
- [FastAPI](https://fastapi.tiangolo.com/) for the excellent web framework

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

**Built with ❤️ for the Automation Anywhere community**