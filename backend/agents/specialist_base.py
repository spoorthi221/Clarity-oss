"""
Base Specialist Agent
Foundation for domain-specific market specialists
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod
from datetime import datetime

logger = logging.getLogger(__name__)


class SpecialistAgent(ABC):
    """
    Base class for specialist agents

    Each specialist:
    - Has domain expertise (via system prompt)
    - Queries Pinecone for relevant context
    - Uses Claude API for reasoning
    - Provides cited, grounded responses
    """

    def __init__(
        self,
        name: str,
        description: str,
        pinecone_namespaces: List[str],
        max_context_chunks: int = 5,
    ):
        """
        Initialize specialist

        Args:
            name: Specialist name
            description: What this specialist does
            pinecone_namespaces: Which Pinecone namespaces to search
            max_context_chunks: Max chunks to retrieve
        """
        self.name = name
        self.description = description
        self.pinecone_namespaces = pinecone_namespaces
        self.max_context_chunks = max_context_chunks

        # Initialize services
        self._init_services()

        logger.info(f"✅ {self.name} initialized")

    def _init_services(self):
        """Initialize embedder, Pinecone, and Claude"""
        try:
            from core.embedder_singleton import get_embedder
            from pipeline.pinecone_upserter import PineconeUpserter
            from services.llm_client import get_llm_client
            from config import settings as _s
            import os

            # Use singleton embedder (shared across all specialists)
            self.embedder = get_embedder()
            self.pinecone = PineconeUpserter()
            # Routed via services.llm_client — DeepSeek V4 by default, Anthropic if LLM_PROVIDER=anthropic.
            self.claude = get_llm_client()

            # Powerful tier for specialists; SPECIALIST_MODEL/SPECIALIST_MODEL_COMPLEX env vars still
            # override (lets you keep using Opus/Sonnet on Anthropic if you flip provider).
            if os.getenv("USE_OPUS_FOR_COMPLEX") == "1":
                self.model = os.getenv("SPECIALIST_MODEL_COMPLEX", _s.llm_model)
            else:
                self.model = os.getenv("SPECIALIST_MODEL", _s.llm_model)

        except Exception as e:
            logger.error(f"Error initializing services: {e}")
            raise

    @abstractmethod
    def get_system_prompt(self) -> str:
        """
        Get the specialist's system prompt

        This defines the agent's expertise and behavior
        """
        pass

    def calculate_confidence(
        self,
        context_chunks: List[Dict[str, Any]],
        response_text: str,
        query: str,
    ) -> float:
        """
        Calculate confidence score for response (not hardcoded!)

        Factors:
        1. Context quality (avg chunk relevance score)
        2. Citation count (more citations = more grounded)
        3. Context availability (enough relevant data?)
        4. Query clarity (specific vs vague)

        Args:
            context_chunks: Retrieved context chunks with scores
            response_text: Generated response
            query: User's query

        Returns:
            Confidence score (0.0-1.0)
        """
        if not context_chunks:
            return 0.1  # Low confidence if no context

        # Factor 1: Average context quality (70%)
        avg_chunk_score = sum(c['score'] for c in context_chunks) / len(context_chunks)
        context_quality = avg_chunk_score

        # Factor 2: Citation density (20%)
        import re
        citation_matches = re.findall(r'\[Source \d+\]', response_text)
        citation_count = len(citation_matches)

        # Ideal: 1 citation per 2 chunks
        ideal_citations = len(context_chunks) / 2
        citation_score = min(citation_count / ideal_citations, 1.0) if ideal_citations > 0 else 0.5

        # Factor 3: Context sufficiency (10%)
        # More chunks (up to a point) = better coverage
        chunk_count_score = min(len(context_chunks) / 7, 1.0)  # Ideal: 7 chunks

        # Weighted combination
        confidence = (
            context_quality * 0.70 +
            citation_score * 0.20 +
            chunk_count_score * 0.10
        )

        # Penalties

        # Penalty if response admits limitation
        limitation_phrases = [
            "i don't have", "i cannot", "not available", "insufficient data",
            "no specific data", "based on limited", "cannot provide specific"
        ]
        if any(phrase in response_text.lower() for phrase in limitation_phrases):
            confidence *= 0.7  # 30% penalty for acknowledged limitations

        # Bonus if response has specific data (dates, numbers, company names)
        has_specifics = bool(re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', response_text))  # dates
        has_specifics |= bool(re.search(r'₹[\d,]+', response_text))  # rupee amounts
        has_specifics |= bool(re.search(r'\d+\.\d+%', response_text))  # percentages

        if has_specifics:
            confidence *= 1.1  # 10% bonus for specific data

        # Clamp to [0.0, 1.0]
        confidence = max(0.0, min(1.0, confidence))

        logger.debug(
            f"Confidence calculation: "
            f"chunk_score={avg_chunk_score:.2f}, "
            f"citations={citation_count}, "
            f"chunks={len(context_chunks)}, "
            f"final={confidence:.2f}"
        )

        return round(confidence, 2)

    async def retrieve_context(
        self,
        query: str,
        top_k: Optional[int] = None,
        relevance_threshold: float = 0.70,  # Dynamic filtering
        min_chunks: int = 3,  # Always return at least 3 (if available)
        max_chunks: int = 15,  # Cap at 15 to avoid token bloat
        use_reranking: bool = True,  # Re-rank with cross-encoder
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context from Pinecone with dynamic filtering & re-ranking

        Process:
        1. Parallel namespace queries (2x faster)
        2. Cross-encoder re-ranking (better relevance)
        3. Dynamic filtering by score threshold (quality control)

        Args:
            query: User query
            top_k: Number of chunks to retrieve (default: max_context_chunks)
            relevance_threshold: Minimum score to include chunk (0.70 = 70% similar)
            min_chunks: Minimum chunks to return (even if below threshold)
            max_chunks: Maximum chunks (cap to avoid excessive context)
            use_reranking: Use cross-encoder to re-rank chunks (recommended)

        Returns:
            List of relevant chunks with metadata (filtered by quality & re-ranked)
        """
        if top_k is None:
            top_k = self.max_context_chunks

        try:
            # Embed query
            query_vector = self.embedder.embed_text(query)

            # Query all namespaces in parallel (2x faster!)
            # Request more chunks than needed so we can filter
            fetch_size = max(top_k * 2, max_chunks)

            async def query_namespace(namespace: str):
                """Query single namespace (runs in thread pool)"""
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(
                    None,
                    self.pinecone.query,
                    query_vector,
                    namespace,
                    fetch_size,  # Fetch more, filter later
                    None,  # filter
                    True,  # include_metadata
                )

            # Gather results from all namespaces in parallel
            results = await asyncio.gather(
                *[query_namespace(ns) for ns in self.pinecone_namespaces],
                return_exceptions=True
            )

            # Flatten results
            all_results = []
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Namespace query error: {result}")
                    continue
                all_results.extend(result)

            # Sort by score (highest first)
            all_results.sort(key=lambda x: x['score'], reverse=True)

            # Re-rank with cross-encoder for better relevance (optional but recommended)
            if use_reranking and len(all_results) > 1:
                try:
                    from pipeline.reranker import get_reranker
                    reranker = get_reranker()

                    # Re-rank top candidates
                    candidates = all_results[:max_chunks]
                    all_results = reranker.rerank(query, candidates, top_k=max_chunks)

                    logger.info(f"Re-ranked {len(candidates)} chunks with cross-encoder")
                except Exception as e:
                    logger.warning(f"Re-ranking failed, using vector scores: {e}")

            # Dynamic filtering: only keep high-quality chunks
            filtered_results = []
            low_quality_count = 0

            for chunk in all_results[:max_chunks]:
                if chunk['score'] >= relevance_threshold:
                    filtered_results.append(chunk)
                else:
                    low_quality_count += 1

                # Stop if we have enough high-quality chunks
                if len(filtered_results) >= top_k:
                    break

            # Ensure minimum chunks (even if below threshold)
            if len(filtered_results) < min_chunks and len(all_results) >= min_chunks:
                filtered_results = all_results[:min_chunks]

            # Log filtering stats
            if low_quality_count > 0:
                logger.info(
                    f"Dynamic filtering: kept {len(filtered_results)} chunks "
                    f"(filtered out {low_quality_count} below {relevance_threshold:.2f})"
                )

            return filtered_results

        except Exception as e:
            logger.error(f"Error retrieving context: {e}")
            return []

    def format_context(self, chunks: List[Dict[str, Any]]) -> str:
        """
        Format retrieved chunks into context string

        Args:
            chunks: Retrieved chunks from Pinecone

        Returns:
            Formatted context string with sources
        """
        if not chunks:
            return "No relevant context found in the database."

        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            metadata = chunk.get('metadata', {})
            text = metadata.get('text_preview', 'No text available')
            source = metadata.get('source', 'Unknown')
            date = metadata.get('date', 'Unknown date')

            context_parts.append(
                f"[Source {i}] {source} ({date})\n{text}\n"
            )

        return "\n---\n".join(context_parts)

    async def generate_response_stream(
        self,
        query: str,
        context: str,
        max_tokens: int = 2000,
    ):
        """
        Generate specialist response using Claude (streaming)

        Args:
            query: User query
            context: Retrieved context from Pinecone
            max_tokens: Max response length

        Yields:
            Text chunks as they're generated
        """
        try:
            system_prompt = self.get_system_prompt()

            # Build user message with context
            user_message = f"""Context from Indian market database:

{context}

---

User Question: {query}

Based on the context above, provide a detailed, accurate response. Always cite your sources using [Source N] references."""

            async with self.claude.messages.stream(
                model=self.model,
                max_tokens=max_tokens,
                system=[{
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[
                    {"role": "user", "content": user_message}
                ],
            ) as stream:
                async for text in stream.text_stream:
                    yield text

        except Exception as e:
            logger.error(f"Error generating streaming response: {e}")
            yield f"Error: {str(e)}"

    async def generate_response(
        self,
        query: str,
        context: str,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """
        Generate specialist response using Claude

        Args:
            query: User query
            context: Retrieved context from Pinecone
            max_tokens: Max response length

        Returns:
            Response dict with text and metadata
        """
        try:
            system_prompt = self.get_system_prompt()

            # Build user message with context
            user_message = f"""Context from Indian market database:

{context}

---

User Question: {query}

Based on the context above, provide a detailed, accurate response. Always cite your sources using [Source N] references."""

            response = await self.claude.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=[{
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[
                    {"role": "user", "content": user_message}
                ],
            )

            response_text = response.content[0].text

            usage = response.usage
            cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
            cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
            logger.info(
                "specialist=%s cache_read=%d cache_write=%d input=%d output=%d",
                self.name, cache_read, cache_write,
                usage.input_tokens, usage.output_tokens,
            )

            return {
                "text": response_text,
                "specialist": self.name,
                "model": self.model,
                "tokens_used": usage.input_tokens + usage.output_tokens,
                "cache_read_tokens": cache_read,
                "cache_write_tokens": cache_write,
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return {
                "text": f"Error generating response: {str(e)}",
                "specialist": self.name,
                "error": True,
            }

    async def answer(
        self,
        query: str,
        retrieve_context: bool = True,
    ) -> Dict[str, Any]:
        """
        Main method: Answer user query

        Args:
            query: User query
            retrieve_context: Whether to retrieve context from Pinecone

        Returns:
            Complete response with context and citations
        """
        logger.info(f"{self.name} answering: {query}")

        # Retrieve context
        context_chunks = []
        context_text = ""

        if retrieve_context:
            context_chunks = await self.retrieve_context(query)
            context_text = self.format_context(context_chunks)
            logger.info(f"Retrieved {len(context_chunks)} context chunks")

        # Generate response
        response = await self.generate_response(query, context_text)

        # Calculate dynamic confidence (not hardcoded!)
        confidence = self.calculate_confidence(
            context_chunks,
            response.get('text', ''),
            query
        )

        # Add context metadata
        response['context_chunks_used'] = len(context_chunks)
        response['context'] = context_text if context_chunks else None
        response['confidence'] = confidence  # Dynamic confidence!

        return response

    def __repr__(self):
        return f"{self.name} (namespaces: {', '.join(self.pinecone_namespaces)})"


class SimpleSpecialist(SpecialistAgent):
    """
    Simple specialist for testing
    Can be subclassed with custom system prompts
    """

    def __init__(
        self,
        name: str,
        description: str,
        system_prompt: str,
        pinecone_namespaces: List[str],
        max_context_chunks: int = 5,
    ):
        self.custom_system_prompt = system_prompt
        super().__init__(name, description, pinecone_namespaces, max_context_chunks)

    def get_system_prompt(self) -> str:
        return self.custom_system_prompt


if __name__ == "__main__":
    # Test specialist
    import asyncio
    import os
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    # Create test specialist
    specialist = SimpleSpecialist(
        name="Test Market Specialist",
        description="Test specialist for Indian markets",
        system_prompt="""You are a specialist in Indian stock markets.

You have access to a database of NSE data and market news.
Use the provided context to give accurate, well-cited responses.
Always reference your sources using [Source N] notation.""",
        pinecone_namespaces=["nse_data", "news_data"],
        max_context_chunks=3,
    )

    # Test query
    async def test():
        query = "What are the latest corporate announcements?"
        response = await specialist.answer(query)

        print("\n" + "=" * 60)
        print(f"Query: {query}")
        print("=" * 60)
        print(f"\nResponse:\n{response['text']}")
        print(f"\nContext chunks used: {response['context_chunks_used']}")
        print(f"Tokens: {response.get('tokens_used', 'N/A')}")
        print("=" * 60)

    asyncio.run(test())
