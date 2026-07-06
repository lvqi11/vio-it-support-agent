from io import BytesIO
from urllib.error import HTTPError

from scripts.validate_dify_credentials import _safe_http_error_detail


def test_dify_credential_checker_summarizes_errors_without_secret_body() -> None:
    error = HTTPError(
        url="http://127.0.0.1:8000/api/admin/readiness",
        code=403,
        msg="Forbidden",
        hdrs={},
        fp=BytesIO(
            b'{"error":{"code":"forbidden","message":"secret token leaked in upstream body","request_id":"rid-123"}}'
        ),
    )

    detail = _safe_http_error_detail(error)

    assert detail == "error.code=forbidden request_id=rid-123"
    assert "secret" not in detail
    assert "token" not in detail
    assert "leaked" not in detail
