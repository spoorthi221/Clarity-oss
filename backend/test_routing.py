import asyncio
import os
import sys

# Configure environment before importing Clarity
os.environ["ENABLE_QUERY_CLASSIFICATION"] = "true"
os.environ["ENABLE_RESPONSE_VALIDATION"] = "true"

from agent.agent_manager import agent_manager
import logging

logging.basicConfig(level=logging.INFO)

async def test_supervisor_routing():
    print("\n" + "="*50)
    print("🚀 TESTING SUPERVISOR ROUTING")
    print("="*50)

    agent = agent_manager.get_agent()
    print(f"Agent loaded! Supervisor active: {agent.supervisor is not None}")
    
    test_queries = [
        ("Casual", "Hello there! How are you doing?"),
        ("Market", "What is the current level of NIFTY 50?"),
        ("News", "Why did the IT sector fall so much today?"),
        ("Education", "Can you explain what a P/E ratio is?"),
    ]

    for category, query in test_queries:
        print(f"\n--- Testing [{category}] Query ---")
        print(f"Query: '{query}'")
        try:
            result = await agent.chat(query, user_id="test_user")
            sub_agent = result.get("sub_agent", "unknown")
            guardrail = result.get("guardrail_action", "unknown")
            
            print(f"Routed to:   {sub_agent}")
            print(f"Guardrail:   {guardrail}")
            print(f"Response:    {str(result.get('response', ''))[:100]}...")
            
            # Streaming test
            print("Streaming test... ", end="")
            stream = agent.chat_stream(query, user_id="test_user")
            stream_sub_agent = None
            async for event in stream:
                if event.get("type") == "done":
                    stream_sub_agent = event.get("sub_agent", "unknown")
            print(f"Done.")
            
        except Exception as e:
            print(f"❌ Error during {category} test: {e}")

if __name__ == "__main__":
    asyncio.run(test_supervisor_routing())
