"""Test OpenRouter API."""

import aiohttp
import asyncio
import json


async def test():
    api_key = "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"

    url = "https://openrouter.ai/api/v1/models"

    async with aiohttp.ClientSession(
        headers={
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "https://nexus-ai.dev",
            "X-Title": "NEXUS",
        }
    ) as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            print(f"Status: {resp.status}")
            data = await resp.json()
            models = data.get("data", [])
            print(f"Models: {len(models)}")
            for m in models[:10]:
                print(f"  - {m.get('id')}")


asyncio.run(test())
