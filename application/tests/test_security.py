import pytest
from app.security import UnsafeTarget, validate_public_http_url


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com", "http://localhost",
    "http://127.0.0.1", "http://user:pass@example.com",
])
def test_rejects_unsafe_targets(url):
    with pytest.raises(UnsafeTarget):
        validate_public_http_url(url)
