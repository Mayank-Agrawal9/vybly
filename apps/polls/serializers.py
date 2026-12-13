from rest_framework import serializers

from apps.polls.models import Poll, PollOption, PollVote


class PollOptionSerializer(serializers.ModelSerializer):
    percentage = serializers.SerializerMethodField()

    class Meta:
        model = PollOption
        fields = ["id", "text", "display_order", "vote_count", "percentage"]

    def get_percentage(self, obj):
        total = self.context.get("total_votes", 0)
        if not total:
            return 0.0
        return round((obj.vote_count / total) * 100, 1)


class PollSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    options = serializers.SerializerMethodField()
    total_votes = serializers.SerializerMethodField()
    user_voted_option_id = serializers.SerializerMethodField()

    class Meta:
        model = Poll
        fields = [
            "id",
            "city",
            "city_name",
            "city_slug",
            "question",
            "description",
            "starts_at",
            "expires_at",
            "is_active",
            "total_votes",
            "user_voted_option_id",
            "options",
        ]

    def _total_votes(self, obj):
        return sum(opt.vote_count for opt in obj.options.all())

    def get_total_votes(self, obj):
        return self._total_votes(obj)

    def get_options(self, obj):
        total = self._total_votes(obj)
        return PollOptionSerializer(
            obj.options.all(), many=True, context={"total_votes": total}
        ).data

    def get_user_voted_option_id(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        vote = PollVote.objects.filter(poll=obj, user=request.user).first()
        return str(vote.option_id) if vote else None


class CastVoteSerializer(serializers.Serializer):
    option_id = serializers.UUIDField()
