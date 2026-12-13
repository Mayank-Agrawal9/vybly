from django.core.cache import cache


def cache_get_or_set(key, producer, timeout=300):
    value = cache.get(key)
    if value is not None:
        return value
    value = producer()
    cache.set(key, value, timeout=timeout)
    return value


def invalidate_cache_keys(*keys):
    for key in keys:
        cache.delete(key)
