from __future__ import annotations

from typing import Any


ERROR_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "error": {
            "type": "object",
            "required": ["code", "message", "request_id"],
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "request_id": {"type": "string"},
                "details": {"type": "array", "items": {"type": "object"}},
            },
        }
    },
    "required": ["error"],
}


def build_dify_tool_contract() -> dict[str, Any]:
    return {
        "service": "VI.O",
        "version": "enterprise-api-v1",
        "auth": {
            "header": "X-Service-Token",
            "request_id_header": "X-Request-ID",
            "admin_fallback_header": "X-Admin-Token",
        },
        "error_contract": {
            "shape": {"error": {"code": "string", "message": "string", "request_id": "string"}},
            "common_codes": ["forbidden", "service_unavailable", "validation_error", "internal_error"],
        },
        "tools": [
            {
                "name": "ask_it_knowledge",
                "method": "POST",
                "path": "/api/ask",
                "scope": "public",
                "description": "Ask VI.O for IT knowledge-base assisted support.",
                "body": {
                    "question": "string, required",
                    "user": "string, optional",
                    "department": "string, optional",
                    "response_style": "full | concise | grounded",
                },
            },
            {
                "name": "read_knowledge_dashboard",
                "method": "GET",
                "path": "/api/admin/knowledge-dashboard",
                "scope": "knowledge:read",
                "description": "Read knowledge document counts and last sync status.",
            },
            {
                "name": "sync_bookstack_knowledge",
                "method": "POST",
                "path": "/api/sync-bookstack-knowledge",
                "scope": "knowledge:sync",
                "description": "Sync approved BookStack pages into the local runtime knowledge base.",
            },
            {
                "name": "sync_feishu_knowledge",
                "method": "POST",
                "path": "/api/sync-feishu-knowledge",
                "scope": "knowledge:sync",
                "description": "Sync approved Feishu documents into the local runtime knowledge base.",
            },
            {
                "name": "read_ops_health_summary",
                "method": "GET",
                "path": "/api/admin/ops/health-summary",
                "scope": "ops:read",
                "description": "Read sanitized VI.O and Netdata operations status summary.",
            },
            {
                "name": "read_sync_history",
                "method": "GET",
                "path": "/api/sync-history",
                "scope": "audit:read",
                "description": "Read recent knowledge synchronization history.",
            },
            {
                "name": "read_audit_events",
                "method": "GET",
                "path": "/api/admin/audit-events",
                "scope": "audit:read",
                "description": "Read recent protected API calls without token values.",
            },
            {
                "name": "read_enterprise_readiness",
                "method": "GET",
                "path": "/api/admin/readiness",
                "scope": "audit:read",
                "description": "Read enterprise readiness status without secret values.",
            },
        ],
    }


def build_dify_openapi_spec(server_url: str = "") -> dict[str, Any]:
    servers = [{"url": server_url.rstrip("/")}] if server_url else []
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "VI.O Dify Tool API",
            "version": "enterprise-api-v1",
            "description": "Safe tool surface for Dify workflows. Do not expose raw secrets or internal admin APIs.",
        },
        "servers": servers,
        "components": {
            "securitySchemes": {
                "ServiceToken": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-Service-Token",
                    "description": "Use scoped service tokens. Do not put token values in prompts.",
                },
                "RequestId": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-Request-ID",
                    "description": "Optional caller request ID echoed by VI.O.",
                },
            },
            "schemas": {
                "AskRequest": {
                    "type": "object",
                    "required": ["question"],
                    "properties": {
                        "question": {"type": "string", "minLength": 1, "maxLength": 2000},
                        "user": {"type": "string", "maxLength": 100},
                        "department": {"type": "string", "maxLength": 100},
                        "response_style": {"type": "string", "enum": ["full", "concise", "grounded"], "default": "full"},
                    },
                },
                "ErrorResponse": ERROR_RESPONSE_SCHEMA,
            },
        },
        "paths": {
            "/api/ask": {
                "post": {
                    "operationId": "ask_it_knowledge",
                    "summary": "Ask VI.O IT knowledge base",
                    "security": [],
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/AskRequest"}}},
                    },
                    "responses": _responses("Knowledge-base assisted answer."),
                }
            },
            "/api/admin/knowledge-dashboard": {
                "get": {
                    "operationId": "read_knowledge_dashboard",
                    "summary": "Read knowledge dashboard",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Knowledge dashboard status."),
                    "x-vio-scope": "knowledge:read",
                }
            },
            "/api/sync-bookstack-knowledge": {
                "post": {
                    "operationId": "sync_bookstack_knowledge",
                    "summary": "Sync BookStack knowledge",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("BookStack sync result."),
                    "x-vio-scope": "knowledge:sync",
                }
            },
            "/api/sync-feishu-knowledge": {
                "post": {
                    "operationId": "sync_feishu_knowledge",
                    "summary": "Sync Feishu knowledge",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Feishu sync result."),
                    "x-vio-scope": "knowledge:sync",
                }
            },
            "/api/admin/ops/health-summary": {
                "get": {
                    "operationId": "read_ops_health_summary",
                    "summary": "Read operations health summary",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Sanitized operations health summary."),
                    "x-vio-scope": "ops:read",
                }
            },
            "/api/sync-history": {
                "get": {
                    "operationId": "read_sync_history",
                    "summary": "Read sync history",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Recent sync history."),
                    "x-vio-scope": "audit:read",
                }
            },
            "/api/admin/audit-events": {
                "get": {
                    "operationId": "read_audit_events",
                    "summary": "Read audit events",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Recent protected API audit events without token values."),
                    "x-vio-scope": "audit:read",
                }
            },
            "/api/admin/readiness": {
                "get": {
                    "operationId": "read_enterprise_readiness",
                    "summary": "Read enterprise readiness",
                    "security": [{"ServiceToken": []}],
                    "responses": _responses("Enterprise readiness status without secret values."),
                    "x-vio-scope": "audit:read",
                }
            },
        },
    }


def _responses(success_description: str) -> dict[str, Any]:
    return {
        "200": {
            "description": success_description,
            "content": {"application/json": {"schema": {"type": "object"}}},
        },
        "403": {
            "description": "Forbidden or wrong service token scope.",
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
        },
        "422": {
            "description": "Request validation failed.",
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
        },
        "503": {
            "description": "Required server-side configuration is unavailable.",
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
        },
    }
