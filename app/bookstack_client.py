from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from app.config import get_settings


@dataclass(frozen=True)
class BookStackPageSource:
    page_id: int
    title: str
    category: str
    target: Path


class BookStackClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.bookstack_url.rstrip("/")
        self.token_id = settings.bookstack_token_id
        self.token_secret = settings.bookstack_token_secret
        if not self.base_url or not self.token_id or not self.token_secret:
            raise RuntimeError("BookStack API 配置不完整")

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Token {self.token_id}:{self.token_secret}"
        response = requests.request(
            method,
            f"{self.base_url}{path}",
            headers=headers,
            timeout=30,
            **kwargs,
        )
        response.raise_for_status()
        if response.text:
            return response.json()
        return None

    def list_books(self) -> list[dict[str, Any]]:
        return self.request("GET", "/api/books").get("data", [])

    def find_book(self, name: str) -> dict[str, Any] | None:
        for book in self.list_books():
            if book.get("name") == name:
                return book
        return None

    def create_book(self, name: str, description: str) -> dict[str, Any]:
        existing = self.find_book(name)
        if existing:
            return existing
        return self.request("POST", "/api/books", json={"name": name, "description": description})

    def create_page(self, book_id: int, name: str, markdown: str, tags: list[dict[str, str]] | None = None) -> dict[str, Any]:
        existing = self.find_page(name, book_id)
        payload = {"book_id": book_id, "name": name, "markdown": markdown, "tags": tags or []}
        if existing:
            return self.request("PUT", f"/api/pages/{existing['id']}", json=payload)
        return self.request("POST", "/api/pages", json=payload)

    def find_page(self, name: str, book_id: int | None = None) -> dict[str, Any] | None:
        params: dict[str, Any] = {"filter[name:eq]": name}
        if book_id is not None:
            params["filter[book_id:eq]"] = book_id
        pages = self.request("GET", "/api/pages", params=params).get("data", [])
        return pages[0] if pages else None

    def read_page_markdown(self, page_id: int) -> str:
        page = self.request("GET", f"/api/pages/{page_id}")
        return page.get("markdown") or _html_to_markdown_fallback(page.get("html", ""))


def _html_to_markdown_fallback(html: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()
