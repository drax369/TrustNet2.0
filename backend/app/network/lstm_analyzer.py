import numpy as np
from datetime import datetime
import redis
import json
import time

# ─── Redis connection ─────────────────────────────────────────────────────
try:
    redis_client = redis.Redis(
        host     = "localhost",
        port     = 6379,
        db       = 0,
        decode_responses = True
    )
    redis_client.ping()
    print("[TrustNet] Redis session store connected ✓")
    USE_REDIS = True
except Exception as e:
    print(f"[TrustNet] Redis unavailable — using in-memory fallback: {e}")
    USE_REDIS = False
    from collections import defaultdict
    MEMORY_STORE = defaultdict(list)

SESSION_TTL = 3600  # 1 hour session window


# ─── Session Management ───────────────────────────────────────────────────

def record_request(ip: str, timestamp: float, file_size_mb: float):
    """Record an upload event for an IP address in Redis."""
    event = json.dumps({"timestamp": timestamp, "file_size_mb": file_size_mb})
    key   = f"trustnet:session:{ip}"

    if USE_REDIS:
        redis_client.rpush(key, event)
        redis_client.ltrim(key, -20, -1)   # keep last 20 events
        redis_client.expire(key, SESSION_TTL)
    else:
        MEMORY_STORE[ip].append({
            "timestamp":    timestamp,
            "file_size_mb": file_size_mb
        })
        MEMORY_STORE[ip] = MEMORY_STORE[ip][-20:]


def get_session_events(ip: str) -> list:
    """Retrieve all session events for an IP."""
    key = f"trustnet:session:{ip}"
    if USE_REDIS:
        raw = redis_client.lrange(key, 0, -1)
        return [json.loads(e) for e in raw]
    else:
        return MEMORY_STORE.get(ip, [])


# ─── LSTM Sequence Analysis ───────────────────────────────────────────────

def analyze_upload_sequence(ip: str) -> dict:
    """
    Analyse the upload sequence for an IP.
    Detects bot-like patterns: too fast, too uniform, too many files.
    """
    events   = get_session_events(ip)
    findings = []
    lstm_score = 0

    if len(events) < 2:
        return {
            "lstm_score":      0,
            "events_analyzed": len(events),
            "findings":        ["Insufficient session history for sequence analysis"],
            "risk_flag":       False,
            "session_backend": "redis" if USE_REDIS else "memory"
        }

    timestamps = [e["timestamp"]    for e in events]
    file_sizes = [e["file_size_mb"] for e in events]
    intervals  = [timestamps[i+1] - timestamps[i]
                  for i in range(len(timestamps)-1)]

    # Check 1: Bot-speed uploads
    avg_interval = np.mean(intervals)
    if avg_interval < 2.0 and len(events) >= 3:
        findings.append(
            f"⚠ Uploads averaging {avg_interval:.1f}s apart "
            f"— bot-like upload speed detected"
        )
        lstm_score += 40

    # Check 2: Too many files in short time
    time_span = timestamps[-1] - timestamps[0]
    if len(events) >= 5 and time_span < 60:
        findings.append(
            f"⚠ {len(events)} files uploaded in {time_span:.0f}s "
            f"— abnormal volume for human behaviour"
        )
        lstm_score += 35

    # Check 3: Unnaturally uniform file sizes
    if len(file_sizes) >= 4:
        std_size = np.std(file_sizes)
        if std_size < 0.05:
            findings.append(
                f"⚠ All files nearly identical size "
                f"({np.mean(file_sizes):.2f}MB ± {std_size:.3f}MB) "
                f"— suggests automated document generation"
            )
            lstm_score += 25

    # Check 4: Off-hours activity
    hour = datetime.fromtimestamp(timestamps[-1]).hour
    if hour < 6 or hour > 22:
        findings.append(
            f"⚠ Upload activity at {hour:02d}:00 "
            f"— outside normal banking hours"
        )
        lstm_score += 20

    if not findings:
        findings.append(
            "✓ Upload sequence appears human — no bot-like patterns detected"
        )

    return {
        "lstm_score":      min(lstm_score, 100),
        "events_analyzed": len(events),
        "avg_interval_sec": round(avg_interval, 2) if intervals else 0,
        "findings":        findings,
        "risk_flag":       lstm_score >= 30,
        "session_backend": "redis" if USE_REDIS else "memory"
    }