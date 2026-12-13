from abc import ABC, abstractmethod
from django.db import connection
from django.db.models import Q


class BaseSearchBackend(ABC):
    """
    Search backend interface designed to allow seamless replacement with
    Elasticsearch or OpenSearch without altering API contracts.
    """

    @abstractmethod
    def filter_queryset(self, queryset, query: str, fields: list[str]):
        raise NotImplementedError


class ORMSearchBackend(BaseSearchBackend):
    def filter_queryset(self, queryset, query: str, fields: list[str]):
        if not query:
            return queryset
        cond = Q()
        for field in fields:
            cond |= Q(**{f"{field}__icontains": query})
        return queryset.filter(cond)


class PostgresSearchBackend(BaseSearchBackend):
    def filter_queryset(self, queryset, query: str, fields: list[str]):
        if not query:
            return queryset
        if connection.vendor != "postgresql":
            return ORMSearchBackend().filter_queryset(queryset, query, fields)
        from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector

        vector = SearchVector(*fields)
        search_query = SearchQuery(query)
        fts_qs = (
            queryset.annotate(search=vector, rank=SearchRank(vector, search_query))
            .filter(Q(search=search_query) | self._icontains_q(query, fields))
            .order_by("-rank")
        )
        return fts_qs

    @staticmethod
    def _icontains_q(query: str, fields: list[str]):
        cond = Q()
        for field in fields:
            cond |= Q(**{f"{field}__icontains": query})
        return cond


def get_search_backend() -> BaseSearchBackend:
    if connection.vendor == "postgresql":
        return PostgresSearchBackend()
    return ORMSearchBackend()
