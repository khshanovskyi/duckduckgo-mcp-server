import asyncio
from datetime import datetime, timedelta


class RateLimiter:
    """Token bucket rate limiter for API calls"""

    def __init__(self, requests_per_minute: int = 30):
        self.requests_per_minute = requests_per_minute
        self.requests: list[datetime] = []
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire rate limit token, waiting if necessary"""
        async with self._lock:
            now = datetime.now()
            # Remove requests older than 1 minute
            cutoff = now - timedelta(minutes=1)
            self.requests = [req for req in self.requests if req > cutoff]

            if len(self.requests) >= self.requests_per_minute:
                wait_time = 60 - (now - self.requests[0]).total_seconds()
                if wait_time > 0:
                    await asyncio.sleep(wait_time)
                    # Recheck after sleep
                    now = datetime.now()
                    cutoff = now - timedelta(minutes=1)
                    self.requests = [req for req in self.requests if req > cutoff]

            self.requests.append(now)
