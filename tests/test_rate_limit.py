from app.rate_limit import SlidingWindowRateLimiter


def test_rate_limiter_allows_until_limit_then_blocks() -> None:
    limiter = SlidingWindowRateLimiter(window_seconds=60)

    allowed, retry_after = limiter.allow("client-a", 2)
    assert allowed is True
    assert retry_after == 0

    allowed, retry_after = limiter.allow("client-a", 2)
    assert allowed is True
    assert retry_after == 0

    allowed, retry_after = limiter.allow("client-a", 2)
    assert allowed is False
    assert retry_after > 0


def test_rate_limiter_zero_limit_disables_protection() -> None:
    limiter = SlidingWindowRateLimiter()

    for _ in range(5):
        allowed, retry_after = limiter.allow("client-a", 0)
        assert allowed is True
        assert retry_after == 0
