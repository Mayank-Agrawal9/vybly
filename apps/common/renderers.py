from rest_framework.renderers import JSONRenderer


class StandardJSONRenderer(JSONRenderer):
    """
    Ensures all JSON API responses conform to the standard envelope unless
    already wrapped or emitted by OpenAPI schema views.
    """

    def render(self, data, accepted_media_type=None, renderer_context=None):
        renderer_context = renderer_context or {}
        view = renderer_context.get("view")
        response = renderer_context.get("response")

        # Do not wrap OpenAPI schema payloads
        if view is not None and view.__class__.__name__.startswith("Spectacular"):
            return super().render(data, accepted_media_type, renderer_context)

        if response is not None and response.status_code == 204:
            return super().render(data, accepted_media_type, renderer_context)

        if isinstance(data, dict) and "success" in data:
            return super().render(data, accepted_media_type, renderer_context)

        is_error = response is not None and response.status_code >= 400
        if is_error:
            envelope = {
                "success": False,
                "message": "Validation failed." if response.status_code == 400 else "Request failed.",
                "errors": data if isinstance(data, dict) else {"detail": [str(data)]},
            }
        else:
            envelope = {
                "success": True,
                "message": "Request processed successfully.",
                "data": {} if data is None else data,
                "meta": {},
            }

        return super().render(envelope, accepted_media_type, renderer_context)
