from django.urls import path

from apps.polls.views import (
    DailyVibePollAPIView,
    PollDetailAPIView,
    PollResultsAPIView,
    PollVoteAPIView,
)

urlpatterns = [
    path("polls/daily/", DailyVibePollAPIView.as_view(), name="polls-daily"),
    path("polls/<uuid:id>/", PollDetailAPIView.as_view(), name="poll-detail"),
    path("polls/<uuid:id>/vote/", PollVoteAPIView.as_view(), name="poll-vote"),
    path("polls/<uuid:id>/results/", PollResultsAPIView.as_view(), name="poll-results"),
]
