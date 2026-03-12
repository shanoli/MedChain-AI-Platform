"""
MedChain MCP Client — uses FastMCP's ToolManager for MCP-compliant tool dispatch.

FastMCP.call_tool() wraps _tool_manager.call_tool() but requires a request context
that only exists when serving over SSE/stdio transport. For in-process programmatic
calls within FastAPI, we invoke _tool_manager.call_tool() directly with context=None,
which is fully supported and is the correct MCP protocol path.
"""
import asyncio
import json
from backend.mcp_servers.servers import (
    cold_chain_mcp, inventory_mcp, epidemiology_mcp, workforce_mcp, supply_chain_mcp
)

# Map each tool name to its FastMCP server instance
TOOL_REGISTRY = {
    "temperature_logs": cold_chain_mcp,
    "fridge_health": cold_chain_mcp,
    "cold_chain_breach": cold_chain_mcp,
    "store_inventory": inventory_mcp,
    "expiring_batches": inventory_mcp,
    "stockout_risk": inventory_mcp,
    "disease_bulletin": epidemiology_mcp,
    "outbreak_alerts": epidemiology_mcp,
    "regional_case_trends": epidemiology_mcp,
    "staff_availability": workforce_mcp,
    "shift_schedule": workforce_mcp,
    "workload_index": workforce_mcp,
    "supplier_performance": supply_chain_mcp,
    "delivery_delay": supply_chain_mcp,
    "order_pipeline": supply_chain_mcp,
}


async def call_tool(tool_name: str, **kwargs) -> dict:
    """
    Call an MCP tool using FastMCP's ToolManager (the MCP protocol dispatch layer).
    Uses _tool_manager.call_tool(name, arguments, context=None) which works
    in-process without requiring an active SSE/stdio server request context.
    """
    server = TOOL_REGISTRY.get(tool_name)
    if not server:
        return {"error": f"Tool '{tool_name}' not found in MCP registry"}
    try:
        # Use the MCP ToolManager directly — the authentic protocol layer
        result = await server._tool_manager.call_tool(tool_name, kwargs)
        
        # FastMCP tools return a ToolResult object, not raw dicts.
        # Unwrap it: prefer structured_content (already a dict), else parse text content.
        if isinstance(result, dict):
            return result
        
        # Handle FastMCP ToolResult / CallToolResult objects
        if hasattr(result, 'structured_content') and result.structured_content:
            return result.structured_content
        if hasattr(result, 'content') and result.content:
            first = result.content[0]
            if hasattr(first, 'text'):
                return json.loads(first.text)
        
        # Try data wrapper or raw primitive
        if hasattr(result, 'data'):
            inner = result.data
            if hasattr(inner, 'structured_content') and inner.structured_content:
                return inner.structured_content
            if hasattr(inner, 'content') and inner.content:
                text = inner.content[0].text if hasattr(inner.content[0], 'text') else str(inner.content[0])
                return json.loads(text)
        
        return {"data": result} if result is not None else {}
    except Exception as e:
        return {"error": str(e), "tool": tool_name}


async def call_tools_batch(tool_calls: list) -> list:
    tasks = [call_tool(tc["tool"], **tc.get("args", {})) for tc in tool_calls]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return [
        {"tool": tool_calls[i]["tool"], "result": r if not isinstance(r, Exception) else {"error": str(r)}}
        for i, r in enumerate(results)
    ]


def get_all_tools_schema() -> list:
    return [
        {"name": "temperature_logs", "description": "Cold storage temperature readings", "parameters": {"store_id": "string", "hours": "int"}},
        {"name": "fridge_health", "description": "Fridge health status", "parameters": {"store_id": "string"}},
        {"name": "cold_chain_breach", "description": "Detect cold chain breaches", "parameters": {"store_id": "string"}},
        {"name": "store_inventory", "description": "Store inventory levels", "parameters": {"store_id": "string", "medicine_id": "string optional"}},
        {"name": "expiring_batches", "description": "Expiring medicine batches", "parameters": {"store_id": "string", "within_days": "int"}},
        {"name": "stockout_risk", "description": "Stockout risk assessment", "parameters": {"store_id": "string"}},
        {"name": "disease_bulletin", "description": "Active disease bulletins", "parameters": {"region": "string optional"}},
        {"name": "outbreak_alerts", "description": "Regional outbreak alerts", "parameters": {"region": "string"}},
        {"name": "regional_case_trends", "description": "Disease case trend data", "parameters": {"region": "string", "days": "int"}},
        {"name": "staff_availability", "description": "Staff availability", "parameters": {"store_id": "string"}},
        {"name": "shift_schedule", "description": "Shift schedule", "parameters": {"store_id": "string"}},
        {"name": "workload_index", "description": "Store workload index", "parameters": {"store_id": "string"}},
        {"name": "supplier_performance", "description": "Supplier metrics", "parameters": {"supplier_id": "string optional"}},
        {"name": "delivery_delay", "description": "Delivery delays", "parameters": {"store_id": "string optional"}},
        {"name": "order_pipeline", "description": "Purchase order pipeline", "parameters": {"store_id": "string optional"}},
    ]
