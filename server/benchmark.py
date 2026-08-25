import httpx, time, statistics, asyncio

async def run():
    latencies = []
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        for i in range(100):
            start = time.perf_counter()
            await client.post("/recommend", json={
                "session_id": f"bench_{i}",
                "context": "home_feed",
                "top_k": 10
            })
            latencies.append((time.perf_counter() - start) * 1000)
    print(f"p50: {statistics.median(latencies):.1f}ms")
    print(f"p95: {statistics.quantiles(latencies, n=20)[18]:.1f}ms")
    print(f"mean: {statistics.mean(latencies):.1f}ms")

asyncio.run(run())