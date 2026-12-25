# ShaharVibe Backend

Production-ready Django REST Framework backend for the ShaharVibe city-based local discovery, social, creator collaboration, events, plans, and community platform.

## Architecture & Modules

- **Project Config (`shaharvibe/`)**: Split settings (`base.py`, `development.py`, `production.py`), Celery (`celery.py`), versioned `/api/v1/` routing, OpenAPI/Swagger/ReDoc (`/api/schema/`, `/api/docs/`, `/api/redoc/`).
- **Apps (`apps/`)**:
  - `common`: Base UUID/timestamped models, consistent JSON response envelope, pagination, validators, seed command.
  - `accounts`: Single-identity mobile-number `User`, multi-mode state (`Personal`, `Creator`, `Business`), account deletion requests.
  - `authentication`: Mobile OTP generation/verification/expiry/attempts/cooldown/rate-limiting, pluggable OTP providers, JWT rotation & blacklisting.
  - `cities`: `Country`, `State`, `City`, `CityCategory`, `CityArea`, `UserSelectedCity` (manual city selection, no GPS required).
  - `profiles`: `PersonalProfile`, `InterestTag`, `UserSocialLink`, privacy & activity visibility settings.
  - `places`: `Place`, `PlaceCategory`, `PlaceImage`, `PlaceOpeningHour`, `PlaceBusinessRelation`.
  - `businesses`: Self-service `Business` pages, team members (`Owner`, `Admin`, `Editor`), posts, offers, enquiries, dashboard.
  - `creators`: `CreatorProfile`, `CreatorCategory`, `CreatorPortfolio`, `CreatorSocialLink`, `CreatorAvailability`.
  - `discovery`: City-aware Home Dashboard (separate section selectors) & Explore APIs.
  - `search`: Global Search across people, places, businesses, creators, events, and posts with PostgreSQL FTS support + swappable backend.
  - `social`: Separate one-way `UserFollow` and mutual `ConnectionRequest` workflows.
  - `saved_items`: Explicit-FK bookmark system across Places, Businesses, Creators, Events, Posts, and Plans.
  - `community`: Community posts, creator posts, business announcements (promotional flagged), editorial city news, likes, comments, shares.
  - `polls`: City-based Daily Vibe polls with DB-level single-vote enforcement.
  - `collaborations`: Creator collaboration marketplace (opportunities, applications, status state machine, invitations).
  - `events`: Organized events with capacity-validated RSVPs (`going`, `interested`, `cancelled`).
  - `plans`: User-created casual meetup invitations with join requests and host approvals.
  - `messaging`: Unified REST inbox/conversations/messages + real-time Django Channels WebSocket live chat (`ws/chat/<conversation_id>/`, `ws/inbox/`), attachments, read receipts, typing indicators, muting, and block/privacy enforcement.
  - `notifications`: Category-based notifications, preferences, FCM device registration, Celery dispatch via Firebase Cloud Messaging (`firebase-admin`) with stale token cleanup, and admin topic/user broadcasts.
  - `moderation` & `reports`: User blocking, muting, content reports, admin moderation actions, community guidelines.
  - `analytics`: Real database-backed Business, Creator, and Platform analytics.

## Local Development Setup

1. Create and activate virtual environment & install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
3. Run migrations and seed initial data (Indore, MP, India + categories + clearly marked `[Sample]` records):
   ```bash
   python manage.py migrate
   python manage.py seed_initial_data
   ```
   To seed only cities and categories without illustrative sample records:
   ```bash
   python manage.py seed_initial_data --skip-samples
   ```
4. Run the development server:
   ```bash
   python manage.py runserverUpda
   ```
5. View interactive API docs:
   - Swagger UI: `http://127.0.0.1:8000/api/docs/`
   - ReDoc: `http://127.0.0.1:8000/api/redoc/`
   - OpenAPI Schema: `http://127.0.0.1:8000/api/schema/`

## Running Tests

```bash
python manage.py test
```

## Celery & Redis (Background Tasks)

Start worker and beat scheduler when running with Redis:
```bash
celery -A shaharvibe worker -l info
celery -A shaharvibe beat -l info
```

## Production Deployment Checklist

1. Set `DJANGO_ENV=production` and provide strong `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`.
2. Configure PostgreSQL (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`) and Redis (`REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`).
3. Configure production SMS provider (`OTP_PROVIDER=apps.authentication.providers.WebhookSMSProvider`, `SMS_WEBHOOK_URL`, `SMS_API_KEY`, `SMS_SENDER_ID`). `EXPOSE_DEV_OTP` is strictly disabled in `production.py`.
4. Collect static files and run migrations:
   ```bash
   python manage.py migrate --noinput
   python manage.py collectstatic --noinput
   ```
5. Serve HTTP + WebSockets via Daphne (ASGI) behind Nginx/TLS:
   ```bash
   daphne -b 0.0.0.0 -p 8000 shaharvibe.asgi:application
   ```

## Live Chat (WebSockets)

Authenticate with a JWT access token via `Authorization: Bearer <access_token>` header or `?token=<access_token>` query parameter:
- Conversation room: `ws://<host>/ws/chat/<conversation_id>/`
  - Send message / reply: `{"type": "message.send", "body": "Hello!", "reply_to": "<message_uuid>"}`
  - Edit / delete message: `{"type": "message.edit", "message_id": "<uuid>", "body": "Updated"}` / `{"type": "message.delete", "message_id": "<uuid>", "scope": "everyone"}`
  - Emoji reaction toggle: `{"type": "reaction.toggle", "message_id": "<uuid>", "emoji": "❤️"}`
  - Typing indicator: `{"type": "typing.start"}` / `{"type": "typing.stop"}`
  - Mark read: `{"type": "message.read"}`
- Personal inbox stream: `ws://<host>/ws/inbox/` (receives real-time `inbox.message` events across all user conversations, including messages sent via REST).
