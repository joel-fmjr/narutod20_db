"""Pagination utilities for API endpoints."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Global paginator with configurable page size via query params."""

    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100
