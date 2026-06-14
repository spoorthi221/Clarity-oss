
import sys
import os
sys.path.insert(0, '/Users/spoorthiv/Desktop/Clarity/backend')

print("Starting debug import...", flush=True)
try:
    print("Importing RAGTool...", flush=True)
    from agent.tools.rag import RAGTool
    print("RAGTool imported.", flush=True)
except Exception as e:
    print(f"Error importing RAGTool: {e}", flush=True)

try:
    print("Importing CLARITY_TOOLS...", flush=True)
    from agent.tools import CLARITY_TOOLS
    print(f"CLARITY_TOOLS imported. Count: {len(CLARITY_TOOLS)}", flush=True)
except Exception as e:
    print(f"Error importing CLARITY_TOOLS: {e}", flush=True)

print("Debug finished.", flush=True)
