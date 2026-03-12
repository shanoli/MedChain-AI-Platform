"""
Test that FastMCP._tool_manager.call_tool works in-process.
This mirrors exactly what client.py now does.
"""
import asyncio, os, sys
sys.path.insert(0, os.getcwd())

from backend.mcp_servers.servers import inventory_mcp, cold_chain_mcp

async def test():
    # Test 1: inventory via _tool_manager (MCP protocol layer)
    print("=== Test 1: store_inventory for MED105 at S102 ===")
    result = await inventory_mcp._tool_manager.call_tool(
        "store_inventory", {"store_id": "S102", "medicine_id": "MED105"}, context=None
    )
    print(f"Result type: {type(result)}")
    print(f"Result: {result}")

    # Test 2: stockout_risk 
    print("\n=== Test 2: stockout_risk for S101 ===")
    result2 = await inventory_mcp._tool_manager.call_tool(
        "stockout_risk", {"store_id": "S101"}, context=None
    )
    print(f"Result2: {result2}")

    # Test 3: fridge_health via cold_chain
    print("\n=== Test 3: fridge_health for S101 ===")
    result3 = await cold_chain_mcp._tool_manager.call_tool(
        "fridge_health", {"store_id": "S101"}, context=None
    )
    print(f"Result3: {result3}")

if __name__ == "__main__":
    asyncio.run(test())
