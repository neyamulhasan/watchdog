"""Simple Redis-backed rate limiting helper."""

from fastapi import status

from app.core.exceptions import AppError
from app.core.redis import RedisLike


async def enforce_rate_limit(
    redis: RedisLike,
    *,
    bucket_key: str,
    limit: int,
    window_seconds: int,
) -> None:
    """Increment a rate-limit counter and raise 429 if the window limit is exceeded."""
    count = await redis.incr(bucket_key)
    if count == 1:
        await redis.expire(bucket_key, window_seconds)
    if count > limit:
        raise AppError(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many requests. Please wait before trying again.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=[{"field": "rate_limit", "reason": f"Limit {limit} per {window_seconds}s"}],
        )
