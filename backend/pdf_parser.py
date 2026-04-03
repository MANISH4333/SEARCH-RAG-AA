"""
PDF Parser Module for the Documentation Pipeline.
Responsible for extracting text from PDFs and converting them to indexable chunks.
"""

import fitz  # PyMuPDF
import re
from typing import List, Dict, Any
from config import CHUNK_SIZE_MIN, CHUNK_SIZE_MAX

class PDFParser:
    def __init__(self):
        self.chunk_size = CHUNK_SIZE_MAX  # Use max chunk size for PDF parsing

    def process_pdf(self, file_path: str, url: str = "") -> List[Dict[str, Any]]:
        """Extract text from a PDF file and return chunks."""
        text = self._extract_text(file_path)
        clean = self._clean_text(text)
        
        # We need a proper title. We can try to extract the first line or use the filename.
        title = self._extract_title(clean, str(file_path))
        
        return self._chunk_text(clean, title, url)

    def _extract_text(self, file_path: str) -> str:
        """Extract all text from a PDF."""
        doc = fitz.open(file_path)
        full_text = []
        for page in doc:
            full_text.append(page.get_text())
        doc.close()
        return "\n\n".join(full_text)

    def _clean_text(self, text: str) -> str:
        """Clean the extracted text."""
        # Replace multiple spaces with single space
        text = re.sub(r' +', ' ', text)
        # Remove consecutive empty lines
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text[0:30000] # Limit to prevent out-of-memory for huge PDFs

    def _extract_title(self, text: str, file_path: str) -> str:
        """Roughly extract a title or default to the file path."""
        lines = text.strip().split('\n')
        for line in lines[:5]:
            if len(line.strip()) > 5:
                # Limit title length
                return line.strip()[:100]
        
        # Fallback to filename
        import os
        return os.path.basename(file_path).replace('.pdf', '')

    def _chunk_text(self, text: str, title: str, url: str) -> List[Dict[str, Any]]:
        """Split text into overlapping chunks."""
        words = text.split()
        chunks = []
        
        overlap_size = 50
        current_idx = 0
        
        while current_idx < len(words):
            end_idx = min(current_idx + self.chunk_size, len(words))
            chunk_words = words[current_idx:end_idx]
            
            chunk_text = " ".join(chunk_words)
            chunks.append({
                "title": f"[PDF Document] {title}",
                "content": chunk_text,
                "url": url,
                "type": "uploaded_pdf"
            })
            
            # Move forward but keep some overlap
            current_idx += (self.chunk_size - overlap_size)
            if current_idx >= len(words) - overlap_size:
                break
                
        return chunks
