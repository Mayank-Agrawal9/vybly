# ShaharVibe Database Entity Relationships & API Endpoint Inventory

## 1. Entity Relationship Summary

- **accounts**: `User` (1) -- (1) `PersonalProfile` (profiles)
- **accounts**: `User` (1) -- (*) `UserAccountMode` (personal, creator, business)
- **accounts**: `User` (1) -- (*) `AccountDeletionRequest`
- **authentication**: `OTPVerification` (mobile_number, otp_hash, purpose, expires_at, attempts)
- **cities**: `Country` (1) -- (*) `State` (1) -- (*) `City` (1) -- (*) `CityArea`
- **cities**: `City` (*) -- (*) `CityCategory`
- **cities**: `User` (1) -- (*) `UserSelectedCity` -- (*) `City`
- **profiles**: `PersonalProfile` (*) -- (*) `InterestTag`, (1) -- (*) `UserSocialLink`, (*) -- (*) `Place` (favourite_places)
- **places**: `PlaceCategory` (1) -- (*) `Place` (1) -- (*) `PlaceImage` / `PlaceOpeningHour`
- **places & businesses**: `Place` (*) -- (`PlaceBusinessRelation`) -- (*) `Business`
- **businesses**: `BusinessCategory` (1) -- (*) `Business` (1) -- (*) `BusinessMember` (user, role=owner/admin/editor)
- **businesses**: `Business` (1) -- (*) `BusinessImage` / `BusinessOpeningHour` / `BusinessSocialLink` / `BusinessFollow` / `BusinessEnquiry` / `BusinessPost` / `BusinessOffer` / `BusinessPageView` / (1) `BusinessPageSettings`
- **creators**: `User` (1) -- (1) `CreatorProfile` (*) -- (`CreatorCategoryRelation`) -- (*) `CreatorCategory`
- **creators**: `CreatorProfile` (1) -- (*) `CreatorPortfolio`, (1) -- (*) `CreatorSocialLink`, (1) -- (1) `CreatorAvailability`
- **social**: `UserFollow` (follower -> following), `ConnectionRequest` (sender -> receiver, status)
- **saved_items**: `SavedItem` (user + explicit nullable FK to Place | Business | CreatorProfile | Event | Post | Plan)
- **community**: `PostCategory` (1) -- (*) `Post` (1) -- (*) `PostImage` / `PostLike` / `PostComment` / `PostShare`
- **polls**: `Poll` (city) (1) -- (*) `PollOption` (1) -- (*) `PollVote` (unique per user+poll)
- **collaborations**: `Business` (1) -- (*) `CollaborationOpportunity` (1) -- (*) `CollaborationApplication` <-- `CreatorProfile`
- **collaborations**: `CollaborationInvitation` (opportunity/business -> creator), `CollaborationActivity`
- **events**: `EventCategory` (1) -- (*) `Event` (city, place?, business?) (1) -- (*) `EventImage` / `EventOrganizer` / `EventRSVP`
- **plans**: `Plan` (host, city, place?) (1) -- (*) `PlanParticipant` / `PlanJoinRequest`
- **messaging**: `Conversation` (type + context FKs) (1) -- (*) `ConversationParticipant` / `Message` / `MessageAttachment` / `MessageReadStatus` / `ConversationMute`
- **notifications**: `Notification`, `NotificationPreference`, `NotificationDevice`
- **search**: `RecentSearch`, `SearchSuggestion`
- **moderation**: `UserBlock`, `UserMute`, `ModerationAction`, `ContentVisibilitySettings`, `CommunityGuidelines`
- **reports**: `ContentReport` (explicit nullable FKs to User | Business | CreatorProfile | Post | Event | Plan)

---

## 2. Complete `/api/v1/` Endpoint Inventory

### Authentication & Accounts
- `POST /api/v1/auth/send-otp/`
- `POST /api/v1/auth/verify-otp/`
- `POST /api/v1/auth/refresh/`
- `POST /api/v1/auth/logout/`
- `POST /api/v1/auth/resend-otp/`
- `GET  /api/v1/auth/me/`
- `POST /api/v1/accounts/delete-request/`
- `GET  /api/v1/modes/`
- `POST /api/v1/modes/activate/`
- `POST /api/v1/modes/switch/`
- `GET  /api/v1/modes/current/`

### Cities & Profiles
- `GET  /api/v1/cities/`
- `GET  /api/v1/cities/search/`
- `GET  /api/v1/cities/{slug}/`
- `POST /api/v1/users/me/change-city/`
- `GET/PUT/PATCH /api/v1/users/me/profile/`
- `GET/PATCH /api/v1/users/me/settings/`
- `GET  /api/v1/users/{username}/`
- `GET  /api/v1/users/{username}/activity/`

### Discovery, Places, Businesses, Creators, Search
- `GET  /api/v1/home/`
- `GET  /api/v1/explore/`
- `GET  /api/v1/explore/people/`
- `GET  /api/v1/explore/places/`
- `GET  /api/v1/explore/businesses/`
- `GET  /api/v1/explore/creators/`
- `GET  /api/v1/explore/events/`
- `GET/POST /api/v1/places/`
- `GET  /api/v1/places/categories/`
- `GET  /api/v1/places/trending/`
- `GET/PUT/PATCH/DELETE /api/v1/places/{slug}/`
- `GET  /api/v1/places/{slug}/related/`
- `POST/DELETE /api/v1/places/{id}/save/`
- `POST/GET /api/v1/businesses/`
- `GET  /api/v1/businesses/categories/`
- `GET  /api/v1/businesses/{slug}/`
- `PUT/PATCH /api/v1/businesses/{id}/`
- `POST /api/v1/businesses/{id}/publish/`
- `POST/DELETE /api/v1/businesses/{id}/follow/`
- `POST/DELETE /api/v1/businesses/{id}/save/`
- `GET  /api/v1/businesses/{id}/dashboard/`
- `GET/POST /api/v1/businesses/{id}/posts/`
- `GET/POST /api/v1/businesses/{id}/offers/`
- `POST /api/v1/businesses/{id}/events/`
- `GET/POST /api/v1/businesses/{id}/enquiries/`
- `GET/POST/PATCH/DELETE /api/v1/businesses/{id}/members/`
- `POST /api/v1/creators/activate/`
- `GET  /api/v1/creators/`
- `GET  /api/v1/creators/categories/`
- `PUT/PATCH /api/v1/creators/profile/`
- `GET/POST /api/v1/creators/portfolio/`
- `PUT/PATCH/DELETE /api/v1/creators/portfolio/{id}/`
- `GET  /api/v1/creators/{username}/`
- `GET  /api/v1/search/?q=...`
- `GET  /api/v1/search/suggestions/`
- `GET/DELETE /api/v1/search/recent/`

### Social, Saved Items, Community, Polls
- `POST   /api/v1/social/follow/{user_id}/`
- `DELETE /api/v1/social/unfollow/{user_id}/`
- `POST   /api/v1/social/connect/{user_id}/`
- `POST   /api/v1/social/connections/{id}/accept/`
- `POST   /api/v1/social/connections/{id}/decline/`
- `POST   /api/v1/social/connections/{id}/cancel/`
- `GET    /api/v1/social/followers/`
- `GET    /api/v1/social/following/`
- `GET    /api/v1/social/connections/`
- `GET    /api/v1/social/connection-requests/`
- `POST/GET /api/v1/saved-items/`
- `DELETE /api/v1/saved-items/{id}/`
- `POST/GET /api/v1/posts/`
- `GET/PUT/PATCH/DELETE /api/v1/posts/{id}/`
- `POST/DELETE /api/v1/posts/{id}/like/`
- `POST/GET /api/v1/posts/{id}/comments/`
- `POST /api/v1/posts/{id}/share/`
- `GET  /api/v1/polls/daily/`
- `GET  /api/v1/polls/{id}/`
- `POST /api/v1/polls/{id}/vote/`
- `GET  /api/v1/polls/{id}/results/`

### Collaborations, Events, Plans
- `POST/GET /api/v1/collaborations/opportunities/`
- `GET/PATCH /api/v1/collaborations/opportunities/{id}/`
- `POST /api/v1/collaborations/opportunities/{id}/apply/`
- `GET  /api/v1/collaborations/applications/`
- `GET  /api/v1/collaborations/applications/{id}/`
- `POST /api/v1/collaborations/applications/{id}/shortlist/`
- `POST /api/v1/collaborations/applications/{id}/accept/`
- `POST /api/v1/collaborations/applications/{id}/decline/`
- `POST /api/v1/collaborations/applications/{id}/withdraw/`
- `POST/GET /api/v1/collaborations/invitations/`
- `POST /api/v1/collaborations/invitations/{id}/accept/`
- `POST /api/v1/collaborations/invitations/{id}/decline/`
- `GET/POST /api/v1/events/`
- `GET/PUT/PATCH /api/v1/events/{id}/`
- `POST/DELETE /api/v1/events/{id}/rsvp/`
- `GET  /api/v1/events/{id}/attendees/`
- `POST/GET /api/v1/plans/`
- `GET/PUT/PATCH /api/v1/plans/{id}/`
- `POST /api/v1/plans/{id}/join/`
- `POST /api/v1/plans/{id}/accept-request/`
- `POST /api/v1/plans/{id}/decline-request/`
- `POST /api/v1/plans/{id}/leave/`
- `POST /api/v1/plans/{id}/cancel/`

### Messaging, Notifications, Moderation, Reports, Analytics, Admin, Docs
- `GET  /api/v1/inbox/`
- `GET  /api/v1/inbox/starred/`
- `POST /api/v1/inbox/conversations/`
- `POST /api/v1/inbox/groups/`
- `POST /api/v1/inbox/groups/join/{token}/`
- `GET/PATCH /api/v1/inbox/conversations/{id}/`
- `GET/POST /api/v1/inbox/conversations/{id}/messages/`
- `GET  /api/v1/inbox/conversations/{id}/media/`
- `GET  /api/v1/inbox/conversations/{id}/pinned/`
- `POST /api/v1/inbox/conversations/{id}/read/`
- `POST /api/v1/inbox/conversations/{id}/mute/`
- `POST /api/v1/inbox/conversations/{id}/pin/`
- `POST /api/v1/inbox/conversations/{id}/archive/`
- `POST /api/v1/inbox/conversations/{id}/clear/`
- `POST /api/v1/inbox/conversations/{id}/members/`
- `DELETE /api/v1/inbox/conversations/{id}/members/{user_id}/`
- `POST /api/v1/inbox/conversations/{id}/members/{user_id}/role/`
- `POST /api/v1/inbox/conversations/{id}/leave/`
- `POST/DELETE /api/v1/inbox/conversations/{id}/invite-link/`
- `PATCH/DELETE /api/v1/inbox/messages/{id}/`
- `POST /api/v1/inbox/messages/{id}/react/`
- `POST /api/v1/inbox/messages/{id}/forward/`
- `POST/DELETE /api/v1/inbox/messages/{id}/pin/`
- `POST/DELETE /api/v1/inbox/messages/{id}/star/`
- `GET  /api/v1/inbox/messages/{id}/read-by/`
- `WS   /ws/chat/{conversation_id}/` (real-time messages, replies, edits, deletes, reactions, typing, read receipts, pins, group updates)
- `WS   /ws/inbox/` (real-time user inbox stream)
- `GET  /api/v1/notifications/`
- `GET  /api/v1/notifications/unread-count/`
- `POST /api/v1/notifications/{id}/read/`
- `POST /api/v1/notifications/read-all/`
- `DELETE /api/v1/notifications/{id}/`
- `GET/PATCH /api/v1/notifications/preferences/`
- `POST/GET /api/v1/notifications/devices/`
- `POST/GET /api/v1/reports/`
- `GET  /api/v1/reports/my-reports/`
- `POST/DELETE /api/v1/users/{id}/block/`
- `GET  /api/v1/users/me/blocked/`
- `POST/DELETE /api/v1/users/{id}/mute/`
- `GET  /api/v1/guidelines/`
- `GET  /api/v1/analytics/creator/`
- `GET  /api/v1/analytics/platform/`
- `GET  /api/v1/admin-panel/...` (moderation actions, reports review, account suspension, verification/publication review)
- `GET  /api/schema/`, `GET /api/docs/`, `GET /api/redoc/`
