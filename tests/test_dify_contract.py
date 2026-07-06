import json
from pathlib import Path

from app.dify_contract import build_dify_openapi_spec, build_dify_tool_contract

ROOT = Path(__file__).resolve().parents[1]


def test_dify_tool_contract_lists_safe_tools_without_secrets() -> None:
    contract = build_dify_tool_contract()
    tool_names = {tool["name"] for tool in contract["tools"]}

    assert "ask_it_knowledge" in tool_names
    assert "read_ops_health_summary" in tool_names
    assert "sync_bookstack_knowledge" in tool_names

    serialized = str(contract).lower()
    assert "token_id" not in serialized
    assert "token_secret" not in serialized
    assert "llm_api_key" not in serialized


def test_dify_openapi_spec_exposes_safe_import_surface() -> None:
    spec = build_dify_openapi_spec("http://127.0.0.1:8000")

    assert spec["openapi"].startswith("3.")
    assert spec["servers"][0]["url"] == "http://127.0.0.1:8000"
    assert "/api/ask" in spec["paths"]
    assert "/api/admin/ops/health-summary" in spec["paths"]
    assert spec["paths"]["/api/ask"]["post"]["security"] == []
    assert spec["paths"]["/api/admin/ops/health-summary"]["get"]["x-vio-scope"] == "ops:read"

    serialized = str(spec).lower()
    assert "token_secret" not in serialized
    assert "bookstack_token" not in serialized
    assert "llm_api_key" not in serialized


def test_exported_dify_openapi_matches_current_contract() -> None:
    exported = json.loads((ROOT / "integrations/dify/openapi.json").read_text(encoding="utf-8"))
    expected = build_dify_openapi_spec("http://127.0.0.1:8000")

    assert exported == expected
