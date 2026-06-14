
import langchain.agents
import inspect

print("Dir of langchain.agents:")
print(dir(langchain.agents))

try:
    from langchain.agents import AgentExecutor
    print("Found AgentExecutor in langchain.agents")
except ImportError:
    print("AgentExecutor NOT in langchain.agents")

try:
    from langchain.agents.agent import AgentExecutor
    print("Found AgentExecutor in langchain.agents.agent")
except ImportError:
    print("AgentExecutor NOT in langchain.agents.agent")
