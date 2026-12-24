import os
import json
import asyncio
import httpx2 as httpx
from dotenv import load_dotenv
from mcp.client.streamable_http import streamable_http_client
from mcp import ClientSession

load_dotenv()

WANT = ["knowledgebase_upload_document", "knowledgebase_document_status",
        "knowledgebase_search", "artifact_put",
        "conversation_add_message", "track_token_usage"]

async def main():
    headers = {
        "Authorization": f"Bearer {os.getenv('MEKO_API_KEY')}",
        "X-API-Key": os.getenv("MEKO_API_KEY")
    }
    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(os.getenv("MEKO_ENDPOINT_URL"), http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                with open("tools.txt", "w", encoding="utf-8") as f:
                    for t in tools.tools:
                        if t.name in WANT:
                            f.write(f"\n=== {t.name} ===\n{t.description}\n")
                            f.write(json.dumps(t.input_schema, indent=2))
                print("tools.txt Done")

if __name__ == "__main__":
    asyncio.run(main())