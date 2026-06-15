"""Base class for all platform publishers.

Each platform implementation lives in its own file. They share this contract:
  - login()      : authenticate (Playwright session or API key)
  - post(post)   : publish a single post; returns the URL on success
  - fetch_comments(post) : return list of dicts {author, text, comment_id}
  - reply(post_url, comment, reply_text) : post a reply
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass

from core.db import Post

log = logging.getLogger(__name__)


@dataclass
class Comment:
    comment_id: str
    author: str
    text: str


class BasePublisher(ABC):
    name: str = "base"

    def __init__(self):
        self.log = logging.getLogger(f"platform.{self.name}")

    @abstractmethod
    def login(self) -> None: ...

    @abstractmethod
    def post(self, post: Post) -> str | None:
        """Publish the post. Returns the post URL on success, None on failure."""

    @abstractmethod
    def fetch_comments(self, post_url: str) -> list[Comment]: ...

    @abstractmethod
    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool: ...
