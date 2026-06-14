import logging
import hashlib
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta

from .redis_cache import RedisCache
from firebase_admin_setup import get_firestore_db
from models.vault import VaultCacheSchema

logger = logging.getLogger(__name__)

class DocumentCacheService:
    """
    Multi-tier caching for document queries.
    Tier 1: Redis (hot cache, 15 min TTL)
    Tier 2: Firestore vault_cache (warm cache, 24h TTL)
    """

    def __init__(self):
        self.redis = RedisCache()
        self.db = get_firestore_db()
        self.redis_ttl = 900  # 15 minutes
        self.firestore_ttl_hours = 24

    def _generate_cache_key(self, uid: str, query: str) -> str:
        """Generate a deterministic hash for a user's query."""
        # Simple normalization
        normalized = query.lower().strip()
        hash_obj = hashlib.sha256(f"{uid}::{normalized}".encode('utf-8'))
        return hash_obj.hexdigest()

    def get_cached_answer(self, uid: str, query: str) -> Optional[Dict[str, Any]]:
        """Retrieve answer from Redis, then Firestore."""
        cache_key = self._generate_cache_key(uid, query)
        
        # 1. Try Redis (Hot cache)
        redis_result = self.redis.get(f"doc_vault_cache:{cache_key}")
        if redis_result:
            logger.info(f"Vault cache HIT (Redis) for {uid} query")
            # Fire-and-forget update to hitcount could go here
            return redis_result
            
        # 2. Try Firestore (Warm cache)
        doc_ref = self.db.collection('users').document(uid).collection('vault_cache').document(cache_key)
        doc = doc_ref.get()
        
        if doc.exists:
            data = doc.to_dict()
            # Check TTL manually if Firestore TTL policies aren't set up
            if 'ttl' in data and data['ttl'].replace(tzinfo=timezone.utc) > datetime.now(timezone.utc):
                logger.info(f"Vault cache HIT (Firestore) for {uid} query")
                
                # Backfill to Redis for next time
                self.redis.set(f"doc_vault_cache:{cache_key}", data['result'], ttl=self.redis_ttl)
                
                # Increment hit count in background
                doc_ref.update({"hitCount": data.get("hitCount", 0) + 1})
                return data['result']
            else:
                # Expired
                doc_ref.delete()
                
        logger.debug(f"Vault cache MISS for {uid} query")
        return None

    def cache_answer(self, uid: str, query: str, result: Dict[str, Any], source_doc_ids: List[str]):
        """Save answer to both Redis and Firestore."""
        cache_key = self._generate_cache_key(uid, query)
        
        # 1. Save to Redis
        self.redis.set(f"doc_vault_cache:{cache_key}", result, ttl=self.redis_ttl)
        
        # 2. Save to Firestore
        ttl_date = datetime.now(timezone.utc) + timedelta(hours=self.firestore_ttl_hours)
        
        cache_entry = VaultCacheSchema(
            query=query,
            result=result,
            sourceDocIds=source_doc_ids,
            ttl=ttl_date,
            hitCount=0
        )
        
        doc_ref = self.db.collection('users').document(uid).collection('vault_cache').document(cache_key)
        doc_ref.set(cache_entry.model_dump())
        logger.info(f"Cached answer for {uid} query: {query[:30]}...")

    def invalidate_for_document(self, uid: str, doc_id: str):
        """
        When a document is updated/deleted, we need to clear cache entries that relied on it.
        Firestore search query on sourceDocIds array-contains.
        """
        logger.info(f"Invalidating cache for doc {doc_id} of user {uid}")
        
        cache_ref = self.db.collection('users').document(uid).collection('vault_cache')
        query = cache_ref.where("sourceDocIds", "array_contains", doc_id)
        
        docs = query.stream()
        for doc in docs:
            # Delete from Redis
            self.redis.delete(f"doc_vault_cache:{doc.id}")
            # Delete from Firestore
            doc.reference.delete()

document_cache_service = DocumentCacheService()
