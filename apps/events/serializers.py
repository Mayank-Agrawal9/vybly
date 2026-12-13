from rest_framework import serializers

from apps.cities.models import City
from apps.events.models import Event, EventCategory, EventImage, EventOrganizer, EventRSVP, RSVPStatusChoices
from apps.places.models import Place


class EventCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = EventCategory
        fields = ["id", "name", "slug", "description", "icon", "display_order"]


class EventImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventImage
        fields = ["id", "image", "caption", "display_order"]


class EventOrganizerSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventOrganizer
        fields = ["id", "name", "role", "business", "user"]


class EventListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    place_name = serializers.CharField(source="place.name", read_only=True, default=None)
    going_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "category",
            "category_name",
            "image",
            "city",
            "city_name",
            "city_slug",
            "venue",
            "place",
            "place_name",
            "business",
            "start_datetime",
            "end_datetime",
            "price",
            "capacity",
            "going_count",
            "publication_status",
            "created_at",
        ]

    def get_going_count(self, obj):
        return obj.rsvps.filter(status=RSVPStatusChoices.GOING).count()


class EventDetailSerializer(EventListSerializer):
    gallery = EventImageSerializer(many=True, read_only=True)
    organizers = EventOrganizerSerializer(many=True, read_only=True)
    my_rsvp_status = serializers.SerializerMethodField()

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + ["gallery", "organizers", "my_rsvp_status"]

    def get_my_rsvp_status(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        rsvp = obj.rsvps.filter(user=request.user).first()
        return rsvp.status if rsvp else None


class EventWriteSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)
    category = serializers.PrimaryKeyRelatedField(queryset=EventCategory.objects.filter(is_active=True))
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True))
    place = serializers.PrimaryKeyRelatedField(
        queryset=Place.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Event
        fields = [
            "title",
            "slug",
            "description",
            "category",
            "image",
            "city",
            "venue",
            "place",
            "start_datetime",
            "end_datetime",
            "price",
            "capacity",
            "publication_status",
        ]


class EventRSVPActionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            (RSVPStatusChoices.GOING, "Going"),
            (RSVPStatusChoices.INTERESTED, "Interested"),
        ],
        default=RSVPStatusChoices.GOING,
    )


class EventAttendeeSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    username = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = EventRSVP
        fields = ["id", "user_id", "username", "full_name", "status", "created_at"]

    def get_username(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.username if p else None

    def get_full_name(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.full_name if p else ""
