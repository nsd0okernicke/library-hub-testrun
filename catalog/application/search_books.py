"""SearchBooks use case (CAT-1): filtered, paginated catalog search.

Rules encoded here (filter/pagination validation); matching, ordering and
paging themselves live behind the :class:`BookRepository` port:

- ``title``, ``author`` and ``genre`` are optional filters. An absent or
  empty value means "no filter" and is passed to the repository as ``None``.
- ``page`` defaults to 1 and must be >= 1.
- ``page_size`` defaults to 20 and must satisfy 1 <= page_size <= 100.
- Any other pagination value raises :class:`InvalidSearchQuery` (HTTP 400).
"""

from __future__ import annotations

from dataclasses import dataclass

from catalog.domain.book import Book
from catalog.domain.ports import BookRepository

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


class InvalidSearchQuery(ValueError):
    """Raised when a search's pagination values are out of range (HTTP 400)."""


@dataclass(frozen=True)
class SearchPage:
    """One page of search results plus the total match count and paging used."""

    entries: tuple[Book, ...]
    total: int
    page: int
    page_size: int


class SearchBooks:
    """Filter and paginate catalog books through the BookRepository port."""

    def __init__(self, repository: BookRepository) -> None:
        """Bind the use case to its repository port."""
        self._repository = repository

    async def __call__(
        self,
        title: str | None = None,
        author: str | None = None,
        genre: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> SearchPage:
        """Validate the query, run the search, and return the result page."""
        page = _validate_paging("page", page, DEFAULT_PAGE, 1, None)
        page_size = _validate_paging("page_size", page_size, DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE)
        entries, total = await self._repository.search(
            _optional_filter(title),
            _optional_filter(author),
            _optional_filter(genre),
            page,
            page_size,
        )
        return SearchPage(entries=tuple(entries), total=total, page=page, page_size=page_size)


def _optional_filter(value: str | None) -> str | None:
    """Map an absent or blank filter to None (matches every book)."""
    if value is None or not value.strip():
        return None
    return value.strip()


def _validate_paging(
    name: str, value: int | None, default: int, minimum: int, maximum: int | None
) -> int:
    """Apply a paging default and enforce its inclusive range."""
    if value is None:
        return default
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise InvalidSearchQuery(f"{name} must be an integer >= {minimum}")
    if maximum is not None and value > maximum:
        raise InvalidSearchQuery(f"{name} must be an integer <= {maximum}")
    return value
