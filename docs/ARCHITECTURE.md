# Vybly Backend Architecture & Database Design

## 1. Overview
Vybly is a city-centric local discovery, social, creator collaboration, events, and community backend built with **Django 6.1** and **Django REST Framework**.

The architecture preserves the existing `vybly` project root while organizing all business domains under `apps/` with strict domain boundaries, explicit relational modeling, a unified JSON response contract, service/selector separation, and background processing via Celery + Redis.

---

## 2. Directory & Application Structure

```text
vybly/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   └── DEPLOYMENT.md
├── vybly/                      # Django project configuration
│   ├── __init__.py             # Exports Celery app
│   ├── asgi.py
│   ├── wsgi.py
│   ├── celery.py               # Celery app & beat schedule configuration
│   ├── urls.py                 # Versioned /api/v1/ + Swagger/ReDoc routes
│   └── settings/
│       ├── __init__.py
│       ├── base.py             # Shared settings, DRF, JWT, Spectacular, Celery
│       ├── development.py      # SQLite/Postgres dev, console/dev OTP provider, Silk
│       └── production.py       # Hardened Postgres, Redis cache, HSTS/SSL, prod SMS
└── apps/
    ├── common/                 # Base models, response envelope, pagination, validators, seeds
    ├── accounts/               # Custom mobile User, AccountMode state, deletion requests
    ├── authentication/         # Mobile OTP lifecycle, pluggable SMS providers, JWT auth
    ├── cities/                 # Country, State, City, CityCategory, CityArea, UserSelectedCity
    ├── profiles/               # PersonalProfile, InterestTag, SocialPlatform, UserSocialLink, settings
    ├── places/                 # Place, PlaceCategory, PlaceImage, PlaceOpeningHour, PlaceBusinessRelation
    ├── businesses/             # Business, BusinessMember, BusinessPost, BusinessOffer, BusinessEnquiry
    ├── creators/               # CreatorProfile, CreatorCategory, CreatorPortfolio, CreatorAvailability
    ├── discovery/              # Home Dashboard sections & Explore APIs
    ├── social/                 # UserFollow & ConnectionRequest (strictly separate)
    ├── saved_items/            # Unified explicit-FK SavedItem across 6 entity types
    ├── community/              # Posts (personal, creator, business, city news, community), likes, comments
    ├── polls/                  # Daily Vibe city polls, options, transactional one-vote constraints
    ├── collaborations/         # Opportunities, Applications, Invitations, Activity log
    ├── events/                 # Organized Events, Organizers, Categories, RSVPs
    ├── plans/                  # User-created casual Plans, JoinRequests, Participants
    ├── messaging/              # Unified Inbox, Conversations, Messages, Attachments, Read/Mute state
    ├── notifications/          # Notifications, Preferences, Devices, Celery dispatch
    ├── search/                 # Global Search (Postgres FTS/Trigram + fallback), suggestions, recent
    ├── moderation/             # UserBlock, UserMute, ModerationAction, ContentVisibilitySettings, Guidelines
    ├── reports/                # ContentReport for users, businesses, creators, posts, events, plans
    └── analytics/              # Real DB-backed Business, Creator, and Platform analytics
```

---

## 3. Core Architectural Principles

1. **Single Identity, Multi-Mode Accounts**:
   - Every user authenticates once via normalized E.164 mobile number + OTP (`apps.accounts.User`).
   - Personal mode is active by default on account creation.
   - Creator mode activates only after creating/completing a `CreatorProfile`.
   - Business mode activates only after creating or joining a `Business` via `BusinessMember`.
   - Switching modes updates `User.active_mode` without altering login credentials or personal profile data.

2. **City as First-Class Context**:
   - No hardcoded city logic. Indore, Madhya Pradesh, India is seeded via management commands.
   - `UserSelectedCity` records current and historical manual city selection. No GPS/background location tracking is required.

3. **Strict Entity Separation**:
   - **Place vs Business**: `Place` = physical destination/venue/area; `Business` = self-service merchant/brand page. Linked explicitly via `PlaceBusinessRelation`.
   - **Event vs Plan**: `Event` = organized activity with RSVP (`going`, `interested`, `cancelled`) and optional price/capacity; `Plan` = user-created casual meetup invitation with join requests and host approval.
   - **Follow vs Connect**: `UserFollow` is asymmetric one-way following; `ConnectionRequest` is mutual connection with `pending -> accepted | declined | cancelled`. Following never creates a connection.

4. **Explicit Relational Integrity & Performance**:
   - UUID primary keys and `created_at` / `updated_at` timestamps via `UUIDTimeStampedModel`.
   - `UniqueConstraint` and `CheckConstraint` enforce business invariants at the database level (e.g., one vote per user per poll, no self-follow/self-block, unique saved item per entity).
   - `select_related`, `prefetch_related`, `annotate`, and `aggregate` prevent N+1 queries.
   - User-aware cache keys for permission-sensitive endpoints; city-scoped cache keys for public read-heavy discovery.

5. **Standard API Envelope**:
   - All API responses conform to:
     - Success: `{"success": true, "message": "...", "data": ..., "meta": {...}}`
     - Error: `{"success": false, "message": "...", "errors": {...}}`
