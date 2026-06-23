import redis
import time
from fastapi import HTTPException, Request

# ─── Redis connection ─────────────────────────────────────────────────────
try:
    redis_client = redis.Redis(
        host="localhost", port=6379,
        db=1, decode_responses=True
    )
    redis_client.ping()
    print("[TrustNet] Rate limiter connected to Redis ✓")
    USE_REDIS = True
except Exception:
    print("[TrustNet] Rate limiter using in-memory fallback")
    USE_REDIS = False
    from collections import defaultdict
    MEMORY_COUNTS = defaultdict(list)


# ─── Rate limit configs ───────────────────────────────────────────────────
LIMITS = {
    "analyze":  {"requests": 20,  "window": 60},   # 20 per minute
    "login":    {"requests": 5,   "window": 60},   # 5 per minute
    "default":  {"requests": 100, "window": 60},   # 100 per minute
}


def check_rate_limit(request: Request, endpoint: str = "default"):
    """
    Check if IP has exceeded rate limit for this endpoint.
    Raises 429 if limit exceeded.
    """
    ip     = request.client.host
    config = LIMITS.get(endpoint, LIMITS["default"])
    limit  = config["requests"]
    window = config["window"]
    now    = time.time()
    key    = f"trustnet:ratelimit:{endpoint}:{ip}"

    if USE_REDIS:
        pipe = redis_client.pipeline()
        pipe.zremrangebyscore(key, 0, now - window)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, window)
        results = pipe.execute()
        count = results[2]
    else:
        # In-memory fallback
        timestamps = MEMORY_COUNTS[key]
        timestamps = [t for t in timestamps if now - t < window]
        timestamps.append(now)
        MEMORY_COUNTS[key] = timestamps
        count = len(timestamps)

    if count > limit:
        raise HTTPException(
            status_code = 429,
            detail      = f"Rate limit exceeded. "
                          f"Max {limit} requests per {window}s. "
                          f"Please wait before retrying."
        )