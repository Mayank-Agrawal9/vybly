from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.cities.selectors import get_active_cities_queryset, search_active_cities
from apps.cities.serializers import ChangeCitySerializer, CityDetailSerializer, CityListSerializer
from apps.cities.services import change_user_city
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response


class CityListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CityListSerializer
    filterset_fields = ["is_featured", "state", "country", "category__slug"]
    search_fields = ["name", "slug", "state__name", "country__name"]
    ordering_fields = ["display_order", "name", "is_featured"]

    def get_queryset(self):
        return get_active_cities_queryset()


class CitySearchAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CityListSerializer

    def get_queryset(self):
        query = self.request.query_params.get("q", "")
        return search_active_cities(query)


class CityDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = CityDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return get_active_cities_queryset().prefetch_related("areas")

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(
            data=self.get_serializer(instance).data,
            message="City retrieved successfully.",
        )


class ChangeUserCityAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ChangeCitySerializer, summary="Manually change current user's selected city")
    def post(self, request):
        serializer = ChangeCitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        city = serializer.validated_data["city"]
        selection = change_user_city(request.user, city)
        return success_response(
            data={
                "selected_city": CityListSerializer(city).data,
                "selected_at": selection.selected_at,
            },
            message=f"City changed to {city.name} successfully.",
            status_code=status.HTTP_200_OK,
        )
