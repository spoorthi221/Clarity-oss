"""
Clarity Backend Main Entry Point
FastAPI application with core endpoints
"""

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import logging
import os
import time
from datetime import datetime
from contextlib import asynccontextmanager
from collections import defaultdict

from config import settings
from database import init_db

# ── Sentry error tracking (optional — only if DSN configured) ──────────────
_sentry_dsn = os.environ.get("SENTRY_DSN", "")
if _sentry_dsn:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration
        sentry_sdk.init(
            dsn=_sentry_dsn,
            integrations=[FastApiIntegration(), StarletteIntegration()],
            traces_sample_rate=0.1,
            environment=os.environ.get("APP_ENV", "development"),
            send_default_pii=False,
        )
        logging.getLogger(__name__).info("Sentry initialized successfully")
    except ImportError:
        logging.getLogger(__name__).warning("sentry-sdk not installed, skipping Sentry initialization")
    except Exception as e:
        logging.getLogger(__name__).warning(f"Sentry initialization failed: {e}")
from routes.auth import router as auth_router
from routes.user import router as user_router
from routes.chat import router as chat_router
from routes.brief_v2 import router as brief_router  # New comprehensive brief
from routes.research import router as research_router  # Stock research reports
from routes.vault import router as vault_router
from routes.gamification import router as gamification_router

# Try to import Pinecone upserter (optional for Phase 1)
try:
    from sys import path as sys_path
    from pathlib import Path
    sys_path.insert(0, str(Path(__file__).parent.parent))
    from pipeline.pinecone_upserter import PineconeUpserter
    PINECONE_AVAILABLE = True
except Exception as e:
    PINECONE_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning(f"Pinecone not available: {e}")

# Configure logging — respects LOG_LEVEL env var (DEBUG for full tool/agent traces)
_log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, _log_level, logging.INFO),
    format="%(asctime)s %(levelname)-8s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
# Quiet noisy libraries unless we're in DEBUG
if _log_level != "DEBUG":
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("google").setLevel(logging.WARNING)
    logging.getLogger("grpc").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
logger.info(f"Clarity backend starting — log_level={_log_level}")


# Lifespan context manager for startup/shutdown
# Note: At startup, background services (moderation, event monitor, news) can trigger many
# API calls (Claude/Tavily) before any user request. Delays and lighter first runs are used
# to spread load; see BACKGROUND_*_DELAY_SECONDS and refresh(initial_run=True).
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized!")

    # Check the active LLM provider's key (defaults to DeepSeek; ANTHROPIC_API_KEY only
    # required for vision OCR fallback or LLM_PROVIDER=anthropic).
    import os
    _provider = (os.getenv("LLM_PROVIDER") or "deepseek").strip().lower()
    _dk = os.getenv("DEEPSEEK_API_KEY", "").strip()
    _ak = os.getenv("ANTHROPIC_API_KEY", "").strip()

    if _provider == "anthropic":
        if not _ak:
            logger.warning(
                "LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set — chat will fail with 401. "
                "Get a key at https://console.anthropic.com"
            )
        elif not _ak.startswith("sk-ant-"):
            logger.warning("ANTHROPIC_API_KEY doesn't look valid (expected sk-ant-...).")
    else:
        # DeepSeek default
        if not _dk:
            logger.warning(
                "DEEPSEEK_API_KEY is not set — chat, classification, extraction will fail with 401. "
                "Get a key at https://platform.deepseek.com"
            )
        try:
            from services.llm_client import active_provider_label
            logger.info(f"LLM provider: {active_provider_label()}")
        except Exception:
            pass

    if not _ak:
        logger.info(
            "ANTHROPIC_API_KEY not set — vision OCR fallback (scanned PDFs in vault, image chat) "
            "will be disabled. Set the key to enable that path."
        )

    # Initialize Firebase
    try:
        from firebase_admin_setup import initialize_firebase
        initialize_firebase()
        logger.info("✅ Firebase initialized!")
    except Exception as e:
        logger.warning(f"⚠️ Firebase not initialized: {e}")

    # Validate production configuration
    try:
        issues = settings.validate_production_config()
        if issues:
            for issue in issues:
                logger.warning(f"CONFIG ISSUE: {issue}")
        else:
            logger.info("✅ Production config validation passed")
    except Exception as e:
        logger.warning(f"⚠️ Config validation error: {e}")

    # Validate Redis connectivity for production
    try:
        from services.redis_cache import RedisCache
        RedisCache.validate_for_production(settings.app_env)
    except Exception as e:
        logger.warning(f"⚠️ Redis validation error: {e}")

    # Pinecone connectivity check
    try:
        if PINECONE_AVAILABLE:
            _pc_upserter = PineconeUpserter()
            _pc_stats = _pc_upserter.index.describe_index_stats()
            _total_vectors = _pc_stats.get("total_vector_count", 0) if isinstance(_pc_stats, dict) else getattr(_pc_stats, "total_vector_count", 0)
            logger.info(f"✅ Pinecone connected — {_total_vectors} vectors in index")
        else:
            _dev_envs_pc = ("development", "dev", "local", "test")
            if settings.app_env.lower() not in _dev_envs_pc:
                logger.error(
                    "PRODUCTION ERROR: Pinecone is not available. "
                    "RAG search, document embeddings, and market intelligence will not work. "
                    "Check PINECONE_API_KEY and PINECONE_INDEX_NAME environment variables."
                )
            else:
                logger.warning("Pinecone not available (acceptable in dev environment)")
    except Exception as e:
        _dev_envs_pc = ("development", "dev", "local", "test")
        if settings.app_env.lower() not in _dev_envs_pc:
            logger.error(f"PRODUCTION ERROR: Pinecone connectivity check failed: {e}")
        else:
            logger.warning(f"⚠️ Pinecone connectivity check failed: {e}")

    # Start background moderation agent
    try:
        from services.moderation_agent import moderation_agent
        await moderation_agent.start()
        logger.info("✅ Moderation agent started!")
    except Exception as e:
        logger.warning(f"⚠️ Moderation agent not started: {e}")

    # Start Live Event Monitor (continuous background monitoring)
    # Initial refresh is delayed and uses Redis cache + background_mode (no Anthropic)
    _event_monitor_task = None
    try:
        from services.live_event_monitor import live_event_monitor
        import asyncio
        import os
        _event_delay = int(os.getenv("BACKGROUND_EVENT_MONITOR_DELAY_SECONDS", "120"))

        async def _start_event_monitor():
            try:
                if _event_delay > 0:
                    await asyncio.sleep(_event_delay)
                await live_event_monitor.refresh(initial_run=True)
                logger.info("✅ Live Event Monitor initial fetch complete")
                # Start the continuous background loop after initial fetch
                await live_event_monitor.start_background_monitoring()
            except Exception as e:
                logger.warning(f"⚠️ Event monitor initial fetch failed: {e}")

        # Fire off background task but DON'T wait for it (non-blocking)
        _event_monitor_task = asyncio.create_task(_start_event_monitor())
    except Exception as e:
        logger.warning(f"⚠️ Live Event Monitor not started: {e}")

    # Start News Market Service (10-min auto-refresh)
    # Initial refresh delayed to avoid stacking with event monitor
    _news_service_task = None
    try:
        from services.news_market_service import news_market_service
        import asyncio
        import os
        _news_delay = int(os.getenv("BACKGROUND_NEWS_DELAY_SECONDS", "180"))

        async def _start_news_service():
            try:
                if _news_delay > 0:
                    await asyncio.sleep(_news_delay)
                await news_market_service.refresh()
                logger.info("✅ News Market Service initial fetch complete")
            except Exception as e:
                logger.warning(f"⚠️ News initial fetch failed: {e}")

        asyncio.create_task(_start_news_service())
        _news_service_task = asyncio.create_task(
            news_market_service.start_background_refresh()
        )
        logger.info("✅ News Market Service started! (auto-refreshes every 10 min)")
    except Exception as e:
        logger.warning(f"⚠️ News Market Service not started: {e}")

    # Pre-warm morning brief cache so first page load is instant
    try:
        from services.comprehensive_brief_service import comprehensive_brief_service
        import asyncio

        async def _prewarm_brief():
            await asyncio.sleep(30)  # Wait for news + events to load first
            try:
                await comprehensive_brief_service.generate_brief()
                logger.info("✅ Morning brief pre-warmed (cached for 10 min)")
            except Exception as e:
                logger.warning(f"Brief pre-warm failed (non-fatal): {e}")

        asyncio.create_task(_prewarm_brief())
        logger.info("✅ Morning brief pre-warm scheduled (30s delay)")
    except Exception as e:
        logger.debug(f"Brief pre-warm not started: {e}")

    # Dhan token auto-renewal: renew on startup (after short delay) + every 8h so token never expires
    _dhan_renew_task = None  # noqa: F841 (used at shutdown)
    try:
        import asyncio
        from services.dhan_service import dhan_market_service

        async def _dhan_renew_once():
            """Run one renewal after a short delay so we start with a fresh 24h token."""
            await asyncio.sleep(20)
            if dhan_market_service.is_configured():
                try:
                    ok = await asyncio.to_thread(dhan_market_service.renew_token)
                    if ok:
                        logger.info("Dhan token renewed on startup (valid 24h)")
                    else:
                        logger.warning("Dhan startup renewal failed — set a fresh DHAN_ACCESS_TOKEN from web.dhan.co if needed")
                except Exception as e:
                    logger.warning(f"Dhan startup renewal error: {e}")

        async def _dhan_renew_loop():
            interval = 8 * 3600  # 8 hours — well before 24h expiry
            while True:
                await asyncio.sleep(interval)
                if dhan_market_service.is_configured():
                    try:
                        ok = await asyncio.to_thread(dhan_market_service.renew_token)
                        if ok:
                            logger.info("Dhan token auto-renewed (valid 24h)")
                        else:
                            logger.warning("Dhan auto-renew failed — token may expire; get a new one from web.dhan.co")
                    except Exception as e:
                        logger.warning(f"Dhan auto-renew failed: {e}")

        asyncio.create_task(_dhan_renew_once())
        _dhan_renew_task = asyncio.create_task(_dhan_renew_loop())
        logger.info("✅ Dhan token auto-renewal: startup in 20s, then every 8h")
    except Exception as e:
        logger.debug(f"Dhan auto-renew not started: {e}")

    yield

    # Shutdown
    logger.info("Shutting down...")

    # Stop event monitor
    try:
        from services.live_event_monitor import live_event_monitor as _monitor
        _monitor.stop_background_monitoring()
        if _event_monitor_task:
            _event_monitor_task.cancel()
        logger.info("Live Event Monitor stopped")
    except Exception:
        pass

    # Stop news service
    try:
        from services.news_market_service import news_market_service as _news_svc
        _news_svc.stop_background_refresh()
        if _news_service_task:
            _news_service_task.cancel()
        logger.info("News Market Service stopped")
    except Exception:
        pass

    # Stop Dhan renew loop
    try:
        import asyncio as _asyncio
        if _dhan_renew_task:
            _dhan_renew_task.cancel()
            try:
                await _dhan_renew_task
            except _asyncio.CancelledError:
                pass
            logger.info("Dhan token renewal stopped")
    except NameError:
        pass

    try:
        from services.moderation_agent import moderation_agent as _agent
        await _agent.stop()
    except Exception:
        pass


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="India-first market intelligence AI",
    version="0.1.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — env-configurable origins
# ---------------------------------------------------------------------------
_DEV_ENVS = ("development", "dev", "local", "test")
_cors_env = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()

if _cors_env:
    _cors_origins = [o.strip() for o in _cors_env.split(",") if o.strip()]
elif settings.app_env.lower() in _DEV_ENVS:
    _cors_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8081",

         # Expo / mobile
        "http://192.168.1.4:8081",
        "exp://192.168.1.4:8081",
    ]
else:
    raise ValueError(
        "CORS_ALLOWED_ORIGINS environment variable is required in production. "
        "Set it to a comma-separated list of allowed origins, e.g. "
        "'https://app.clarity.ai,https://clarity.ai'"
    )

logger.info(f"CORS allowed origins: {_cors_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-User-Id", "X-Vault-Token", "X-Request-ID"],
)

# ---------------------------------------------------------------------------
# Security Headers Middleware
# ---------------------------------------------------------------------------

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.app_env not in ("development", "dev", "local", "test"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'"
        return response

app.add_middleware(SecurityHeadersMiddleware)

# ---------------------------------------------------------------------------
# Rate Limiting Middleware (Redis-backed with in-memory fallback)
# ---------------------------------------------------------------------------

# Try to connect to Redis for distributed rate limiting
_rate_limit_redis = None
try:
    import redis as _redis_lib
    _rl_url = os.environ.get("REDIS_URL") or settings.redis_url
    if _rl_url:
        # Upstash / managed Redis — single connection URL (rediss:// for TLS).
        _rl_candidate = _redis_lib.Redis.from_url(_rl_url, decode_responses=True)
        _rl_label = _rl_url.split("@")[-1] if "@" in _rl_url else _rl_url
    else:
        _rl_host = os.environ.get("REDIS_HOST", settings.redis_host)
        _rl_port = int(os.environ.get("REDIS_PORT", settings.redis_port))
        _rl_candidate = _redis_lib.Redis(host=_rl_host, port=_rl_port, db=0, decode_responses=True)
        _rl_label = f"{_rl_host}:{_rl_port}"
    _rl_candidate.ping()
    _rate_limit_redis = _rl_candidate
    logger.info(f"Rate limiter using Redis ({_rl_label})")
except ImportError:
    logger.warning("redis package not installed — rate limiter falling back to in-memory")
except Exception as _rl_err:
    logger.warning(f"Redis not reachable for rate limiter ({_rl_err}) — falling back to in-memory")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """3-tier rate limiter: auth (tight), AI/expensive (moderate), general (relaxed).
    Uses Redis when available, in-memory fallback otherwise."""

    # Expensive AI endpoints that burn API credits
    AI_PREFIXES = (
        "/chat/",
        "/chat/stream",
        "/chat/multimodal",
        "/api/research/",
        "/api/brief/",
        "/api/share/create",
        # Vault: upload + re-process pipelines + LLM-backed insights
        "/vault/upload",
        "/vault/reprocess",
        "/vault/insights/",
        "/vault/intelligence/",
        "/vault/portfolio-valuation",
        # Workbench: per-step execution + report generation (LLM heavy)
        "/workbench/sessions/",
        # Specialist/LangGraph paths
        "/clarity-ai/",
        "/api/v2/query",
    )

    def __init__(self, app, general_rpm: int = 120, ai_rpm: int = 20, auth_rpm: int = 10):
        super().__init__(app)
        self.general_rpm = general_rpm
        self.ai_rpm = ai_rpm
        self.auth_rpm = auth_rpm
        self._requests: Dict[str, list] = defaultdict(list)

    def _clean_old(self, key: str):
        cutoff = time.time() - 60
        self._requests[key] = [t for t in self._requests[key] if t > cutoff]

    def _check_in_memory(self, key: str, limit: int) -> bool:
        self._clean_old(key)
        if len(self._requests[key]) >= limit:
            return False
        self._requests[key].append(time.time())
        return True

    @staticmethod
    def _check_redis(key: str, limit: int) -> bool:
        minute_bucket = int(time.time() // 60)
        redis_key = f"ratelimit:{key}:{minute_bucket}"
        try:
            current = _rate_limit_redis.incr(redis_key)
            if current == 1:
                _rate_limit_redis.expire(redis_key, 60)
            return current <= limit
        except Exception:
            return True  # fail-open

    @staticmethod
    def _peek_uid(authorization: Optional[str]) -> Optional[str]:
        """Extract the JWT 'sub' claim without verification.

        Used only as a rate-limit bucket key; verified auth still runs at
        the route level. A forged token can only attack another (possibly
        non-existent) user's bucket — no weaker than rotating IPs.
        """
        if not authorization or not authorization.startswith("Bearer "):
            return None
        token = authorization.split("Bearer ", 1)[1]
        try:
            from jose import jwt as jose_jwt
            return jose_jwt.get_unverified_claims(token).get("sub")
        except Exception:
            return None

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path

        # Skip rate limiting for health checks
        if path in ("/health", "/healthz", "/ready") or path.endswith(("/health", "/healthz")):
            return await call_next(request)

        # 3-tier: auth (10 RPM) > AI endpoints (20 RPM) > general (120 RPM)
        if path.startswith("/auth/"):
            limit, tier = self.auth_rpm, "auth"
        elif any(path.startswith(p) for p in self.AI_PREFIXES):
            limit, tier = self.ai_rpm, "ai"
        else:
            limit, tier = self.general_rpm, "general"

        # Prefer per-user bucketing when a Bearer token is present so a
        # single user can't burn through quota by cycling IPs. Fall back
        # to client IP for unauthenticated traffic (auth endpoints, etc.).
        uid = self._peek_uid(request.headers.get("authorization"))
        identity = f"uid:{uid}" if uid else f"ip:{client_ip}"
        key = f"{identity}:{tier}"

        if _rate_limit_redis is not None:
            allowed = self._check_redis(key, limit)
        else:
            allowed = self._check_in_memory(key, limit)

        if not allowed:
            # Emit audit log for rate limit breach
            try:
                import asyncio as _audit_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _audit_dt
                breach_entry = AuditLogEntry(
                    event_type="admin.rate_limit_breach",
                    user_id=None,
                    ip_address=client_ip,
                    action="read",
                    result="failure",
                    metadata={"tier": tier, "limit": limit, "path": path},
                    timestamp=_audit_dt.utcnow(),
                    request_id=str(uuid.uuid4())[:8],
                )
                _audit_asyncio.create_task(audit_service.log(breach_entry))
            except Exception:
                pass  # Audit failure must never block rate limiting

            return Response(
                content='{"detail":"Rate limit exceeded. Try again in a minute."}',
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": "60"},
            )
        return await call_next(request)

app.add_middleware(RateLimitMiddleware, general_rpm=120, ai_rpm=20, auth_rpm=10)

# ---------------------------------------------------------------------------
# Request / Response Logging Middleware
# ---------------------------------------------------------------------------
_req_logger = logging.getLogger("clarity.requests")

_LOGGING_SKIP_PATHS = frozenset(("/health", "/healthz", "/ready"))
_LOGGING_SKIP_PREFIXES = ("/static/",)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Compact one-line request log: METHOD /path STATUS DURATIONms"""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Skip noisy endpoints
        if path in _LOGGING_SKIP_PATHS or any(path.startswith(p) for p in _LOGGING_SKIP_PREFIXES):
            return await call_next(request)

        start = time.monotonic()
        response = await call_next(request)
        duration_ms = int((time.monotonic() - start) * 1000)

        status = response.status_code
        line = f"{request.method} {path} {status} {duration_ms}ms"

        if status >= 400:
            _req_logger.info(line)
        else:
            _req_logger.debug(line)

        return response


app.add_middleware(RequestLoggingMiddleware)

# ---------------------------------------------------------------------------
# Audit Logging Middleware
# ---------------------------------------------------------------------------
from middleware.audit_middleware import AuditMiddleware

app.add_middleware(AuditMiddleware)

# ---------------------------------------------------------------------------
# Global Exception Handler
# ---------------------------------------------------------------------------
from fastapi.responses import JSONResponse
import traceback
import uuid

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())[:8]
    logger.error(
        f"[{request_id}] Unhandled exception on {request.method} {request.url.path}: {exc}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "request_id": request_id,
            "detail": str(exc) if settings.app_env in ("development", "dev", "local", "test") else "An unexpected error occurred",
        },
    )

# Include routers
app.include_router(auth_router)
app.include_router(user_router)
app.include_router(chat_router)
app.include_router(brief_router)  # New comprehensive brief v2
app.include_router(research_router)  # Stock research reports
from routes.voice import router as voice_router
app.include_router(voice_router)

# Document Vault & Gamification
app.include_router(vault_router)
app.include_router(gamification_router)

# Clarity AI Intelligence
from routes.clarity_ai import router as clarity_ai_router
app.include_router(clarity_ai_router)

# Workbench (workflow engine)
from routes.workbench import router as workbench_router
app.include_router(workbench_router)

# Memory router
try:
    from routes.memory import router as memory_router
    app.include_router(memory_router)
    logger.info("✓ Memory routes registered")
except Exception as e:
    logger.warning(f"Memory routes not available: {e}")

# Clarity V2 router (new fast+quality architecture)
try:
    from routes.clarity_v2 import router as clarity_v2_router
    app.include_router(clarity_v2_router)
    logger.info("✓ Clarity V2 routes registered")
except Exception as e:
    logger.warning(f"Clarity V2 routes not available: {e}")

# Indian Market routes (fundamentals, insiders, holdings, comparison, watchlist)
try:
    from routes.indian_market import router as indian_market_router
    app.include_router(indian_market_router)
    logger.info("✓ Indian Market routes registered")
except Exception as e:
    logger.warning(f"Indian Market routes not available: {e}")

# Shareable insight cards
try:
    from routes.share import router as share_router
    app.include_router(share_router)
    logger.info("✓ Share routes registered")
except Exception as e:
    logger.warning(f"Share routes not available: {e}")

# Admin audit-log query endpoint
try:
    from routes.audit import router as audit_router
    app.include_router(audit_router)
    logger.info("✓ Audit routes registered")
except Exception as e:
    logger.warning(f"Audit routes not available: {e}")

# Notifications: device-token registration + in-app inbox + Expo push
try:
    from routes.notifications import router as notifications_router
    app.include_router(notifications_router)
    logger.info("✓ Notifications routes registered")
except Exception as e:
    logger.warning(f"Notifications routes not available: {e}")

# --- Static files for shareable cards ---
import os
_backend_dir = os.path.dirname(os.path.abspath(__file__))
_static_dir = os.path.join(_backend_dir, "static")
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")


# ============================================================================
# Health & Readiness Endpoints
# ============================================================================

@app.get("/health")
@app.get("/healthz")  # Cloud Run / k8s convention alias for /health
async def health_check():
    """Lightweight liveness probe — always returns 200 if the process is up.

    Routed at both /health and /healthz so default Cloud Run / Kubernetes
    liveness configs work out of the box (most templates probe /healthz).
    """
    return {"status": "healthy", "service": "clarity-api", "version": "1.0.0"}


@app.get("/ready")
async def readiness_check():
    """
    Readiness probe — verifies downstream dependencies (Firestore).
    Returns 200 when the service can handle traffic, 503 otherwise.
    """
    checks: Dict[str, Any] = {}

    # Check Firestore connectivity
    try:
        from firebase_admin import firestore as _fs
        db = _fs.client()
        # Perform a lightweight read to confirm connectivity
        db.collection("_health").limit(1).get()
        checks["firestore"] = "ok"
    except Exception as e:
        checks["firestore"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    status_code = 200 if all_ok else 503
    return Response(
        content=__import__("json").dumps({
            "status": "ready" if all_ok else "degraded",
            "service": "clarity-api",
            "checks": checks,
        }),
        status_code=status_code,
        media_type="application/json",
    )


# ============================================================================
# Pydantic Models
# ============================================================================

class QueryRequest(BaseModel):
    """User query request"""
    text: str
    user_id: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "text": "Why did the market fall today?",
                "user_id": "user123"
            }
        }

class ResponseSource(BaseModel):
    """Source citation"""
    source_type: str
    title: Optional[str] = None
    date: Optional[str] = None
    url: Optional[str] = None

class QueryResponse(BaseModel):
    """Query response"""
    answer: str
    template_used: str
    confidence: float
    is_refusal: bool = False
    sources: List[ResponseSource] = []
    market_snapshot: Optional[dict] = None

    class Config:
        json_schema_extra = {
            "example": {
                "answer": "This is a sample explanation...",
                "template_used": "TEMPLATE_A",
                "confidence": 0.85,
                "is_refusal": False,
                "sources": []
            }
        }

class RetrievalRequest(BaseModel):
    """Retrieval request for vector similarity search"""
    query: str
    top_k: int = 5

    class Config:
        json_schema_extra = {
            "example": {
                "query": "NSE stock market data",
                "top_k": 5
            }
        }

class RetrievalResult(BaseModel):
    """Single retrieval result"""
    id: str
    score: float
    source: str
    ticker: Optional[str] = None
    date_range: Optional[str] = None
    text_preview: Optional[str] = None

class RetrievalResponse(BaseModel):
    """Retrieval response"""
    query: str
    results: List[RetrievalResult]
    total_count: int

# ============================================================================
# Diagnostics
# ============================================================================

@app.get("/config")
async def get_config():
    """Get non-sensitive configuration (dev only)"""
    if settings.app_env != "development":
        raise HTTPException(status_code=403, detail="Not available in production")

    return {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "llm_model": settings.llm_model,
        "pinecone_index": settings.pinecone_index_name,
    }

# ============================================================================
# Live Events API (Real-time event awareness)
# ============================================================================

@app.get("/api/events/latest")
async def get_latest_events(
    limit: int = Query(default=10, le=50),
    min_severity: int = Query(default=2, ge=1, le=5),
):
    """
    Get latest market-moving events tracked by the Live Event Monitor.
    Includes Trump/tariff updates, geopolitical events, RBI/SEBI changes, etc.
    """
    try:
        from services.live_event_monitor import live_event_monitor, EventSeverity

        # Refresh if needed
        if live_event_monitor.needs_refresh():
            await live_event_monitor.refresh()

        severity_map = {
            1: EventSeverity.LOW,
            2: EventSeverity.MODERATE,
            3: EventSeverity.HIGH,
            4: EventSeverity.CRITICAL,
            5: EventSeverity.EXTREME,
        }

        events = live_event_monitor.get_latest_events(
            min_severity=severity_map.get(min_severity, EventSeverity.MODERATE),
            limit=limit,
        )
        critical = live_event_monitor.get_critical_alerts()

        return {
            "events": events,
            "critical_alerts": critical,
            "total": len(events),
            "critical_count": len(critical),
            "last_refresh": live_event_monitor._last_refresh.isoformat() if live_event_monitor._last_refresh else None,
        }
    except ImportError:
        return {"events": [], "critical_alerts": [], "total": 0, "error": "Event monitor not available"}
    except Exception as e:
        logger.error(f"Events API error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/events/critical")
async def get_critical_alerts():
    """Get only HIGH/CRITICAL/EXTREME events from the last 2 hours."""
    try:
        from services.live_event_monitor import live_event_monitor

        if live_event_monitor.needs_refresh():
            await live_event_monitor.refresh()

        alerts = live_event_monitor.get_critical_alerts()
        return {
            "alerts": alerts,
            "count": len(alerts),
            "action_needed": len(alerts) > 0,
        }
    except ImportError:
        return {"alerts": [], "count": 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/events/refresh")
async def force_refresh_events():
    """Manually trigger an event monitor refresh."""
    try:
        from services.live_event_monitor import live_event_monitor
        await live_event_monitor.refresh()
        return {
            "status": "refreshed",
            "total_events": len(live_event_monitor._events),
            "timestamp": datetime.utcnow().isoformat(),
        }
    except ImportError:
        return {"status": "error", "message": "Event monitor not available"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Core Query Endpoint
# ============================================================================

@app.post("/query", response_model=QueryResponse)
async def process_query(request: QueryRequest):
    """
    Process a user query and return an explanation.
    Routes through the same AI agent as /chat for real responses.
    """
    logger.info(f"Processing query: {request.text[:50]}...")

    try:
        from agent.react_agent import agent_manager
        agent = agent_manager.get_agent()
        result = await agent.chat(message=request.text)

        return QueryResponse(
            answer=result.get("response", "Could not generate a response."),
            template_used="REACT_AGENT",
            confidence=0.85,
            is_refusal=False,
            sources=result.get("tools_used", []),
        )

    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

# ============================================================================
# Chart Screenshot Endpoint (serves temp screenshots from the AI agent tool)
# ============================================================================

@app.get("/api/screenshot/{token}")
async def serve_screenshot(token: str):
    """
    Serve a chart screenshot image captured by the AI agent.
    Token is a UUID generated by ChartScreenshotTool — expires after 10 minutes.
    """
    from fastapi.responses import FileResponse
    try:
        from agent.tools.chart_screenshot import get_screenshot_path, cleanup_old_screenshots
        cleanup_old_screenshots()
        path = get_screenshot_path(token)
        if not path:
            raise HTTPException(status_code=404, detail="Screenshot not found or expired")
        import os
        if not os.path.exists(path):
            raise HTTPException(status_code=404, detail="Screenshot file no longer exists")
        return FileResponse(path, media_type="image/png", filename=f"chart_{token[:8]}.png")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Screenshot serve error: {e}")
        raise HTTPException(status_code=500, detail="Could not serve screenshot")


@app.get("/api/market/list")
async def get_market_list():
    """
    Combined market data endpoint for the Home dashboard.
    Returns indices (NIFTY 50, SENSEX, BANK NIFTY) + top stocks.
    """
    try:
        from services.free_market_service import free_market_service
        from datetime import datetime

        # Get index data
        index_data = free_market_service.get_index_data()
        raw_indices = index_data.get("indices", [])

        # Map to frontend MarketIndex format
        indices = []
        for idx in raw_indices:
            indices.append({
                "id": idx["name"].lower().replace(" ", "_"),
                "name": idx["name"],
                "value": idx.get("value", 0),
                "change": idx.get("change", 0),
                "changePercent": idx.get("change_percent", 0),
            })

        # Get top stocks
        stock_data = free_market_service.get_nifty50_stocks()
        raw_stocks = stock_data.get("stocks", [])

        # Map to frontend MarketStock format
        stocks = []
        for s in raw_stocks[:20]:  # Limit to top 20 for dashboard
            stocks.append({
                "id": s.get("symbol", "").lower(),
                "ticker": s.get("symbol", ""),
                "name": s.get("symbol", ""),
                "price": s.get("price", 0),
                "change": s.get("change", 0),
                "changePercent": s.get("change_percent", 0),
                "sparklineData": [],
                "isFavorite": False,
            })

        return {
            "indices": indices,
            "stocks": stocks,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Market list error: {e}")
        return {"indices": [], "stocks": [], "timestamp": "", "error": str(e)}


# ============================================================================
# Retrieval Endpoints (Phase 1)
# ============================================================================

@app.post("/retrieve", response_model=RetrievalResponse)
async def retrieve_similar(request: RetrievalRequest):
    """
    Retrieve similar documents from Pinecone vector database.

    This endpoint:
    1. Embeds the query text
    2. Searches Pinecone for similar vectors
    3. Returns top-k results with metadata

    Phase 1 Feature: RAG (Retrieval-Augmented Generation) foundation
    """
    if not PINECONE_AVAILABLE:
        raise HTTPException(status_code=503, detail="Retrieval service not available")

    logger.info(f"Retrieving similar documents for: {request.query[:50]}...")

    try:
        # Initialize upserter (includes embedder)
        upserter = PineconeUpserter()

        if not upserter.embedder or not upserter.index:
            raise HTTPException(status_code=503, detail="Vector database not connected")

        # Embed query
        query_embedding = upserter.embedder.embed_text(request.query)

        # Query Pinecone
        matches = upserter.query_index(query_embedding.tolist(), top_k=request.top_k)

        # Format results
        results = []
        for match in matches:
            metadata = match.get('metadata', {})
            results.append(RetrievalResult(
                id=match['id'],
                score=round(match['score'], 4),
                source=metadata.get('source', 'unknown'),
                ticker=metadata.get('ticker'),
                date_range=f"{metadata.get('start_date', 'N/A')} to {metadata.get('end_date', 'N/A')}",
                text_preview=metadata.get('text_preview', 'N/A')[:200]
            ))

        return RetrievalResponse(
            query=request.query,
            results=results,
            total_count=len(results)
        )

    except Exception as e:
        logger.error(f"Error retrieving documents: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

@app.get("/retrieve/health")
async def retrieval_health():
    """Check if Pinecone and embedding service are available"""
    if not PINECONE_AVAILABLE:
        return {
            "status": "unavailable",
            "message": "Pinecone dependencies not installed"
        }

    try:
        upserter = PineconeUpserter()
        if upserter.index:
            return {
                "status": "ready",
                "index": upserter.index_name,
                "dimension": upserter.dimension,
                "message": "Vector database connected"
            }
        else:
            return {
                "status": "unavailable",
                "message": "Pinecone API key not configured. Set PINECONE_API_KEY in .env"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

# ============================================================================
# Utility Endpoints
# ============================================================================

@app.get("/templates")
async def get_templates():
    """List available response templates"""
    return {
        "templates": [
            {
                "name": "TEMPLATE_A",
                "type": "EDUCATIONAL",
                "description": "For 'What is...' questions",
                "sections": ["Simple Definition", "How It Works in India", "Why It Matters", "Sources"]
            },
            {
                "name": "TEMPLATE_B",
                "type": "EVENT_ANALYSIS",
                "description": "For 'Why did...' questions",
                "sections": ["What Happened", "Why It Happened", "What Indian History Shows",
                           "What Was Different This Time", "Potential Scenarios", "What We Still Don't Know", "Sources"]
            },
            {
                "name": "TEMPLATE_C",
                "type": "TODAY",
                "description": "For real-time market questions (mini-template)",
                "sections": ["What Happened Today", "Likely Reasons", "What History Suggests", "So What Does This Mean", "What We Still Don't Know"]
            }
        ]
    }

@app.get("/rules")
async def get_clarity_rules():
    """Get Clarity's core rules and guidelines"""
    return {
        "north_star": "If a 10-year-old can understand the explanation, and a regulator can't object to it, we've done our job.",
        "banned_language": [
            "Buy, Sell, Hold",
            "Price Target, Stop Loss",
            "Will (certain), Guaranteed, Definitely",
            "Breakout, Breakdown, Reversal",
            "Should (as advice), I recommend",
            "Massive, Devastating, Catastrophic"
        ],
        "preferred_language": [
            "Historically...",
            "In past Indian market cycles...",
            "Data suggests...",
            "One possible scenario is...",
            "It remains unclear whether...",
            "Based on available information...",
            "What we do not know yet..."
        ],
        "qa_checklist": [
            "15-Year-Old Test",
            "Regulator Test",
            "India-First Test",
            "Uncertainty Test",
            "No-Advice Test",
            "So What Bridge Test",
            "Source Test",
            "Calm Test"
        ]
    }

# ============================================================================
# Root
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint with API documentation"""
    return {
        "name": settings.app_name,
        "description": "India-first market intelligence AI",
        "version": "0.1.0",
        "status": "Phase 0 - Setup Complete",
        "endpoints": {
            "health": "/health",
            "query": "/query (POST)",
            "templates": "/templates",
            "rules": "/rules",
            "market_list": "/api/market/list",
            "docs": "/docs"
        },
        "next_steps": [
            "1. Set up .env with API keys",
            "2. Phase 1: Data ingestion & RAG (weeks 1-2)",
            "3. Phase 2: Query pipeline (weeks 3-4)",
            "4. Phase 3: Today pipeline (weeks 4-5)",
            "5. Phase 4: Frontend (weeks 5-6)"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    use_reload = settings.app_env == "development"
    # With reload, uvicorn needs an import string so it can re-import the app
    if use_reload:
        uvicorn.run(
            "main:app",
            host=settings.backend_host,
            port=settings.backend_port,
            reload=True,
            reload_excludes=["venv/*", "*.pyc", ".git/*", "test_*.py", "*_test.py", "tests/*"],
        )
    else:
        uvicorn.run(
            app,
            host=settings.backend_host,
            port=settings.backend_port,
        )
