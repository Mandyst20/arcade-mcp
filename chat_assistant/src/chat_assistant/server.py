#!/usr/bin/env python3
"""Chat Assistant MCP Server — tools voor gebruik met Claude Code en MCP clients."""

import sys

from arcade_mcp_server import MCPApp

from chat_assistant.tools import (
    escalate_to_human,
    get_company_info,
    search_knowledge_base,
)

app = MCPApp(name="chat_assistant", version="1.0.0", log_level="INFO")

app.add_tool(search_knowledge_base)
app.add_tool(get_company_info)
app.add_tool(escalate_to_human)

if __name__ == "__main__":
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    app.run(transport=transport, host="127.0.0.1", port=8000)
