import asyncio
import json
import logging
import os
import sys

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from services.data_edge_service import data_edge_service
from agent.query_classifier import QueryClassifier, QueryType
from agent.sub_agents.data_edge_agent import DataEdgeAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_classifier():
    print("--- Testing Classifier ---")
    classifier = QueryClassifier()
    
    test_queries = [
        "Please upload this photo of my dog",
        "Save this document to my files",
        "Show me what documents I have saved in my data edge"
    ]
    
    for q in test_queries:
        result = classifier.classify(q)
        print(f"Query: '{q}' -> Type: {result['query_type'].value}")
        assert result['query_type'] == QueryType.DATA_EDGE, f"Failed to classify '{q}' as DATA_EDGE"
        
    print("Classifier tests passed.\n")

def test_data_edge_agent():
    print("--- Testing Data Edge Agent ---")
    agent = DataEdgeAgent()
    tools = agent.get_tools()
    
    print(f"Agent Name: {agent.name}")
    print(f"Tools loaded: {[t.name for t in tools]}")
    assert len(tools) == 4, "Should have 4 tools (upload, view, update, delete)"
    
    print("Data Edge Agent tests passed.\n")

async def test_data_edge_service_mocked():
    # Since we might not have a valid firebase admin setup with a test user,
    # we just verify the service was instantiated correctly
    print("--- Testing Data Edge Service ---")
    print(f"Service loaded: {data_edge_service}")
    print(f"Collection Name: {data_edge_service.collection_name}")
    print("Service instantiation passed.\n")

if __name__ == "__main__":
    test_classifier()
    test_data_edge_agent()
    asyncio.run(test_data_edge_service_mocked())
    print("All verification steps complete.")
