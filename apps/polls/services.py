from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.polls.models import Poll, PollOption, PollVote


def cast_poll_vote(user, poll_id, option_id) -> PollVote:
    with transaction.atomic():
        poll = Poll.objects.select_for_update().filter(id=poll_id).first()
        if not poll:
            raise ValidationError({"poll": "Poll not found."})

        now = timezone.now()
        if not poll.is_active or now < poll.starts_at or now >= poll.expires_at:
            raise ValidationError({"poll": "This poll is closed or has expired."})

        option = PollOption.objects.filter(id=option_id, poll=poll).first()
        if not option:
            raise ValidationError({"option_id": "Invalid option for this poll."})

        if PollVote.objects.filter(poll=poll, user=user).exists():
            raise ValidationError({"poll": "You have already voted in this poll."})

        try:
            vote = PollVote.objects.create(poll=poll, option=option, user=user)
        except IntegrityError as exc:
            raise ValidationError({"poll": "You have already voted in this poll."}) from exc

        PollOption.objects.filter(id=option.id).update(vote_count=F("vote_count") + 1)
        return vote
