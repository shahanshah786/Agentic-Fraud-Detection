import os
import asyncio
import traceback
import httpx2 as httpx
from dotenv import load_dotenv
from mcp.client.streamable_http import streamable_http_client
from mcp import ClientSession

load_dotenv()

MEKO_URL = os.getenv("MEKO_ENDPOINT_URL")
MEKO_KEY = os.getenv("MEKO_API_KEY")

async def check_meko():
    if not MEKO_URL or not MEKO_KEY:
        print("❌ Error: MEKO_ENDPOINT_URL or MEKO_API_KEY is missing in .env file.")
        return

    headers = {
        "Authorization": f"Bearer {MEKO_KEY}",
        "X-API-Key": MEKO_KEY
    }
    print(f"🔗 Connecting to Meko: {MEKO_URL}")

    try:
        async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
            async with streamable_http_client(MEKO_URL, http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    print("✅ Meko Connection Successful! Available tools:")
                    for t in tools.tools:
                        print(f"  - {t.name}: {t.description[:70]}...")
    except Exception as e:
        print("❌ Connection Failed. Exact error details:")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(check_meko())
