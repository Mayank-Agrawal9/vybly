from django.db.models import Q

from apps.cities.models import City


def get_active_cities_queryset():
    return City.objects.select_related("state", "country", "category").filter(
        is_active=True,
        state__is_active=True,
        country__is_active=True,
    )


def search_active_cities(query: str):
    qs = get_active_cities_queryset()
    if not query:
        return qs
    q = query.strip()
    return qs.filter(
        Q(name__icontains=q)
        | Q(slug__icontains=q)
        | Q(state__name__icontains=q)
        | Q(country__name__icontains=q)
    )
