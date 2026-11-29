from .base import BaseAdapter, FetchResult
from .registry import get_adapter, available_sources, register

__all__ = ["BaseAdapter", "FetchResult", "get_adapter", "available_sources", "register"]
