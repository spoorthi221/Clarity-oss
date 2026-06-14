"""
Clarity V2 Core Module
Fast, high-quality Indian market intelligence
"""

from .types import QueryRoute, QueryType, QueryComplexity, PrefetchedData, Response
from .fast_classifier import FastClassifier, get_classifier
from .cache_manager import CacheManager, get_cache_manager
from .data_prefetcher import DataPrefetcher, get_prefetcher
from .specialist_manager import SpecialistManager, get_specialist_manager, SpecialistType
from .embedder_singleton import get_embedder

__all__ = [
    "QueryRoute",
    "QueryType",
    "QueryComplexity",
    "PrefetchedData",
    "Response",
    "FastClassifier",
    "CacheManager",
    "DataPrefetcher",
    "SpecialistManager",
    "SpecialistType",
    "get_classifier",
    "get_cache_manager",
    "get_prefetcher",
    "get_specialist_manager",
    "get_embedder",
]
