"""
Document Processor
Cleans, chunks, and prepares documents for embedding
"""

import logging
from typing import List, Dict, Any
from datetime import datetime
import re
import hashlib

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """
    Process raw scraped documents into embeddable chunks

    Pipeline:
    1. Clean (remove HTML, normalize text)
    2. Chunk (semantic chunking)
    3. Add metadata (source, date, type)
    4. Generate ID
    """

    def __init__(
        self,
        chunk_size: int = 500,  # tokens
        chunk_overlap: int = 50,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def process(self, raw_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Process a single document into chunks

        Args:
            raw_doc: Raw document from scraper

        Returns:
            List of chunks ready for embedding
        """
        # 1. Extract text content
        text = self._extract_text(raw_doc)

        if not text or len(text.strip()) < 50:
            logger.debug(f"Skipping empty document: {raw_doc.get('title', 'Untitled')}")
            return []

        # 2. Clean text
        cleaned = self._clean_text(text)

        # 3. Chunk text
        chunks = self._chunk_text(cleaned)

        # 4. Create chunk documents
        chunk_docs = []

        for i, chunk in enumerate(chunks):
            chunk_doc = {
                "id": self._generate_id(raw_doc, i),
                "text": chunk,
                "metadata": self._extract_metadata(raw_doc, i, len(chunks)),
            }

            chunk_docs.append(chunk_doc)

        return chunk_docs

    def process_batch(
        self,
        raw_docs: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Process multiple documents"""
        all_chunks = []

        for doc in raw_docs:
            chunks = self.process(doc)
            all_chunks.extend(chunks)

        logger.info(f"Processed {len(raw_docs)} docs into {len(all_chunks)} chunks")

        return all_chunks

    def _extract_text(self, doc: Dict[str, Any]) -> str:
        """Extract text content from document"""
        # Different sources have different structures
        source = doc.get("source", "")

        if "ANNOUNCEMENT" in source:
            # Corporate announcement
            parts = [
                doc.get("company", ""),
                doc.get("subject", ""),
                doc.get("category", ""),
            ]
            return " | ".join(p for p in parts if p)

        elif "CIRCULAR" in source:
            # NSE circular
            return doc.get("title", "")

        elif "NEWS" in source:
            # News article
            parts = [
                doc.get("title", ""),
                doc.get("description", ""),
                doc.get("content", ""),
            ]
            return "\n\n".join(p for p in parts if p)

        else:
            # Generic: try common fields
            for field in ["content", "text", "body", "description", "subject"]:
                if field in doc and doc[field]:
                    return doc[field]

            return ""

    def _clean_text(self, text: str) -> str:
        """Clean text"""
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)

        # Remove URLs
        text = re.sub(r'http[s]?://\S+', '', text)

        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove special characters (keep alphanumeric, punctuation)
        text = re.sub(r'[^\w\s.,!?;:()\-₹%/]', '', text)

        return text.strip()

    def _chunk_text(self, text: str) -> List[str]:
        """
        Chunk text into semantic units

        For now: Simple word-based chunking
        Future: Sentence-based or semantic chunking
        """
        words = text.split()

        if len(words) <= self.chunk_size:
            return [text]

        chunks = []

        for i in range(0, len(words), self.chunk_size - self.chunk_overlap):
            chunk_words = words[i:i + self.chunk_size]
            chunk = " ".join(chunk_words)
            chunks.append(chunk)

        return chunks

    def _extract_metadata(
        self,
        doc: Dict[str, Any],
        chunk_index: int,
        total_chunks: int,
    ) -> Dict[str, Any]:
        """Extract metadata for a chunk"""
        metadata = {
            "source": doc.get("source", "UNKNOWN"),
            "chunk_index": chunk_index,
            "total_chunks": total_chunks,
            "scraped_at": doc.get("scraped_at", datetime.now().isoformat()),
        }

        # Add source-specific metadata
        if "ANNOUNCEMENT" in metadata["source"]:
            metadata.update({
                "symbol": doc.get("symbol", ""),
                "company": doc.get("company", ""),
                "date": doc.get("date", ""),
                "category": doc.get("category", ""),
            })

        elif "CIRCULAR" in metadata["source"]:
            metadata.update({
                "title": doc.get("title", ""),
                "url": doc.get("url", ""),
            })

        elif "NEWS" in metadata["source"]:
            metadata.update({
                "title": doc.get("title", ""),
                "url": doc.get("url", ""),
                "published_at": doc.get("published_at", ""),
                "news_source": doc.get("news_source", ""),
            })

        elif "FII_DII" in metadata["source"]:
            metadata.update({
                "date": doc.get("date", ""),
                "fii_net": doc.get("fii_net", 0),
                "dii_net": doc.get("dii_net", 0),
            })

        return metadata

    def _generate_id(self, doc: Dict[str, Any], chunk_index: int) -> str:
        """Generate unique ID for chunk"""
        # Use hash of source + content + chunk index
        source = doc.get("source", "")
        identifier = doc.get("url", "") or doc.get("title", "") or doc.get("subject", "")

        id_string = f"{source}:{identifier}:{chunk_index}"

        return hashlib.sha256(id_string.encode()).hexdigest()[:16]
