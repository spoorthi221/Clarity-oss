"""
Data Edge Agent — Now redirects to the unified MyDataAgent
===========================================================
Kept for backwards compatibility. All data operations go through MyDataAgent.
"""

from .vault_agent import MyDataAgent

# DataEdgeAgent is now just an alias for the unified agent
DataEdgeAgent = MyDataAgent
