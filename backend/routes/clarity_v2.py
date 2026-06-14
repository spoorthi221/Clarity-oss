"""
Clarity V2 Router
Main entry point for the new fast+quality architecture
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import logging
import json
from datetime import datetime

from core import FastClassifier, CacheManager, DataPrefetcher
from core import get_classifier, get_cache_manager, get_prefetcher, get_specialist_manager
from core.types import QueryComplexity, Response
from handlers.simple_handler import get_simple_handler
from handlers.template_handler import get_template_handler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v2", tags=["clarity-v2"])


class QueryRequest(BaseModel):
    """V2 Query Request"""
    query: str
    user_id: Optional[str] = None


class QueryResponse(BaseModel):
    """V2 Query Response"""
    answer: str
    sources: list
    confidence: float
    path: str  # "simple", "specialist", "research", "cached"

    # Performance
    response_time_ms: Optional[int] = None
    classification_time_ms: Optional[int] = None

    # Metadata
    query_type: Optional[str] = None
    from_cache: bool = False


@router.post("/query", response_model=QueryResponse)
async def query_v2(request: QueryRequest):
    """
    Clarity V2 Query Endpoint

    New architecture:
    1. Fast classification (50ms)
    2. Check cache (10ms)
    3. Parallel data prefetch (1-2s)
    4. Route to handler (simple/specialist/research)
    5. Return response

    Expected performance:
    - Simple queries: <1s
    - Medium queries: 2-3s
    - Complex queries: 4-6s
    """

    start_time = datetime.utcnow()

    try:
        # Step 1: Fast Classification
        classify_start = datetime.utcnow()
        classifier = get_classifier()
        query_route = classifier.classify(request.query)
        classify_time = int((datetime.utcnow() - classify_start).total_seconds() * 1000)

        logger.info(
            f"Query classified: type={query_route.query_type.value}, "
            f"complexity={query_route.complexity.value}, "
            f"time={classify_time}ms"
        )

        # Step 2: Check Cache
        cache_manager = await get_cache_manager()

        if query_route.cache_eligible:
            cached = await cache_manager.get(request.query)

            if cached:
                total_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)

                logger.info(f"Returning cached response (total time: {total_time}ms)")

                return QueryResponse(
                    answer=cached.response,
                    sources=cached.sources,
                    confidence=cached.confidence,
                    path=f"{cached.path}_cached",
                    response_time_ms=total_time,
                    classification_time_ms=classify_time,
                    query_type=query_route.query_type.value,
                    from_cache=True,
                )

        # Step 3: Prefetch Data in Parallel
        prefetcher = get_prefetcher()
        prefetch_data = await prefetcher.fetch_all(request.query, query_route)

        logger.info(f"Prefetch complete: {prefetch_data.get_summary()}")

        # Step 4: Route to Handler
        response = await route_to_handler(request.query, query_route, prefetch_data)

        # Step 5: Cache Response (if eligible)
        if query_route.cache_eligible and response.confidence > 0.8:
            await cache_manager.set(
                request.query,
                response,
                ttl=query_route.cache_ttl,
            )

        # Calculate total time
        total_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        response.response_time_ms = total_time

        logger.info(
            f"Response generated: path={response.path}, "
            f"total_time={total_time}ms, "
            f"confidence={response.confidence:.2f}"
        )

        return QueryResponse(
            answer=response.text,
            sources=response.sources,
            confidence=response.confidence,
            path=response.path,
            response_time_ms=total_time,
            classification_time_ms=classify_time,
            query_type=query_route.query_type.value,
            from_cache=False,
        )

    except Exception as e:
        logger.error(f"Query error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def route_to_handler(query: str, query_route, prefetch_data):
    """Route query to appropriate handler"""

    # TEMPLATE path: Pre-computed responses (instant, zero-cost)
    template_handler = get_template_handler()
    if await template_handler.can_handle(query_route):
        logger.info("Routing to TEMPLATE handler (instant, zero-cost)")
        return await template_handler.handle(query, query_route, prefetch_data)

    # SIMPLE path: Template-based (no LLM)
    if query_route.complexity == QueryComplexity.SIMPLE:
        handler = get_simple_handler()

        if await handler.can_handle(query_route):
            logger.info("Routing to SIMPLE handler (template-based)")
            return await handler.handle(query, query_route, prefetch_data)

    # MEDIUM/COMPLEX path: Specialist agents with RAG
    specialist_manager = get_specialist_manager()
    specialist_type = specialist_manager.select_specialist(query_route.query_type.value)

    if specialist_type:
        logger.info(f"Routing to SPECIALIST: {specialist_type.value}")

        try:
            # Get response from specialist
            response = await specialist_manager.answer(query, specialist_type)

            # Convert to Response format
            return Response(
                text=response.get("text", ""),
                sources=[{"text": f"Specialist: {response.get('specialist', 'Unknown')}",
                         "metadata": {"context_chunks": response.get("context_chunks_used", 0)}}],
                confidence=response.get("confidence", 0.5),  # Use dynamic confidence!
                path=f"specialist_{specialist_type.value}",
                query_type=query_route.query_type.value,
            )
        except Exception as e:
            logger.error(f"Specialist error: {e}")
            # Fall through to fallback

    # Fallback: Use existing ReAct agent
    logger.info("Falling back to existing ReAct agent")
    return await fallback_to_agent(query, prefetch_data)


async def fallback_to_agent(query: str, prefetch_data):
    """Fallback to existing ReAct agent"""

    from agent.react_agent import agent_manager

    agent = agent_manager.get_agent()
    result = await agent.chat(message=query)

    return Response(
        text=result.get("response", "Could not generate response"),
        sources=result.get("tools_used", []),
        confidence=0.85,
        path="agent_fallback",
        query_type=None,
    )


@router.post("/query/stream")
async def query_v2_stream(request: QueryRequest):
    """
    Clarity V2 Streaming Query Endpoint

    Streams response as tokens are generated from Claude
    Provides instant feedback - first token in <1s instead of waiting 5-7s

    Returns: Server-Sent Events (SSE) stream
    """

    async def event_generator():
        try:
            # Step 1: Fast Classification
            classifier = get_classifier()
            query_route = classifier.classify(request.query)

            # Send classification info
            yield f"data: {json.dumps({'type': 'classification', 'query_type': query_route.query_type.value, 'complexity': query_route.complexity.value})}\n\n"

            # Step 2: Check Cache
            cache_manager = await get_cache_manager()
            if query_route.cache_eligible:
                cached = await cache_manager.get(request.query)
                if cached:
                    yield f"data: {json.dumps({'type': 'cache_hit', 'from_cache': True})}\n\n"
                    yield f"data: {json.dumps({'type': 'text', 'content': cached.response})}\n\n"
                    yield f"data: {json.dumps({'type': 'done', 'confidence': cached.confidence})}\n\n"
                    return

            # Step 3: Prefetch Data
            prefetcher = get_prefetcher()
            prefetch_data = await prefetcher.fetch_all(request.query, query_route)

            # Step 4: Select Specialist
            specialist_manager = get_specialist_manager()
            specialist_type = specialist_manager.select_specialist(query_route.query_type.value)

            if specialist_type:
                yield f"data: {json.dumps({'type': 'specialist', 'name': specialist_type.value})}\n\n"

                # Get specialist
                if not specialist_manager._initialized:
                    specialist_manager._initialize_specialists()

                specialist = specialist_manager._specialists.get(specialist_type)

                # Retrieve context
                context_chunks = await specialist.retrieve_context(request.query)
                context_text = specialist.format_context(context_chunks)

                yield f"data: {json.dumps({'type': 'context', 'chunks': len(context_chunks)})}\n\n"

                # Stream response
                full_text = ""
                async for chunk in specialist.generate_response_stream(request.query, context_text):
                    full_text += chunk
                    yield f"data: {json.dumps({'type': 'text', 'content': chunk})}\n\n"

                # Cache if eligible
                if query_route.cache_eligible:
                    from core.types import Response
                    response = Response(
                        text=full_text,
                        sources=[{"text": f"Specialist: {specialist.name}"}],
                        confidence=0.95,
                        path=f"specialist_{specialist_type.value}",
                        query_type=query_route.query_type.value,
                    )
                    await cache_manager.set(request.query, response, ttl=query_route.cache_ttl)

                yield f"data: {json.dumps({'type': 'done', 'confidence': 0.95})}\n\n"

            else:
                yield f"data: {json.dumps({'type': 'error', 'message': 'No specialist available'})}\n\n"

        except Exception as e:
            logger.error(f"Streaming error: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.get("/stats")
async def get_stats():
    """Get V2 system statistics"""

    cache_manager = await get_cache_manager()
    cache_stats = cache_manager.get_stats()

    specialist_manager = get_specialist_manager()
    specialists = specialist_manager.get_specialist_info()

    return {
        "version": "v2",
        "cache": cache_stats,
        "handlers": {
            "simple": "active",
            "specialist": "active",
        },
        "specialists": specialists,
    }
