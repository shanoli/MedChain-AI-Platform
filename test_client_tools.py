
import asyncio
import os
import sys

# Ensure backend is in path
sys.path.insert(0, os.getcwd())

from backend.mcp_servers.client import call_tool

async def test_tools():
    print("Testing supplier_performance...")
    res1 = await call_tool("supplier_performance")
    print(f"Result 1: {res1}")
    
    print("\nTesting delivery_delay...")
    res2 = await call_tool("delivery_delay")
    print(f"Result 2: {res2}")
    
    print("\nTesting store_inventory for S101...")
    res3 = await call_tool("store_inventory", store_id="S101")
    print(f"Result 3: {res3}")

if __name__ == "__main__":
    asyncio.run(test_tools())
