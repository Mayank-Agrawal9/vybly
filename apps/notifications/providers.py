import json
import logging
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import firebase_admin
from django.conf import settings
from django.utils.module_loading import import_string
from firebase_admin import credentials, exceptions as firebase_exceptions, messaging

logger = logging.getLogger(__name__)

_firebase_lock = threading.Lock()
FCM_MAX_BATCH_SIZE = 500


@dataclass
class PushSendResult:
    success_count: int = 0
    failure_count: int = 0
    invalid_tokens: list[str] = field(default_factory=list)


class BasePushProvider(ABC):
    @abstractmethod
    def send_multicast(
        self,
        tokens: list[str],
        title: str,
        body: str = "",
        data: dict | None = None,
        badge: int | None = None,
    ) -> PushSendResult:
        raise NotImplementedError

    @abstractmethod
    def send_to_topic(
        self,
        topic: str,
        title: str,
        body: str = "",
        data: dict | None = None,
    ) -> str | None:
        raise NotImplementedError


class DevelopmentPushProvider(BasePushProvider):
    """
    Development push provider that logs FCM payloads without contacting Firebase.
    """

    def send_multicast(
        self,
        tokens: list[str],
        title: str,
        body: str = "",
        data: dict | None = None,
        badge: int | None = None,
    ) -> PushSendResult:
        logger.info(
            "[DEV PUSH] tokens=%d title=%r body=%r data=%s badge=%s",
            len(tokens),
            title,
            body,
            data,
            badge,
        )
        return PushSendResult(success_count=len(tokens), failure_count=0, invalid_tokens=[])

    def send_to_topic(
        self,
        topic: str,
        title: str,
        body: str = "",
        data: dict | None = None,
    ) -> str | None:
        logger.info(
            "[DEV TOPIC PUSH] topic=%r title=%r body=%r data=%s",
            topic,
            title,
            body,
            data,
        )
        return f"dev-topic-{topic}"


def get_firebase_app():
    """
    Lazily initializes and returns the singleton Firebase Admin App using
    FIREBASE_CREDENTIALS_PATH, FIREBASE_CREDENTIALS_JSON, or Application Default Credentials.
    """
    with _firebase_lock:
        try:
            return firebase_admin.get_app()
        except ValueError:
            pass

        cred_json = (getattr(settings, "FIREBASE_CREDENTIALS_JSON", "") or "").strip()
        cred_path = (getattr(settings, "FIREBASE_CREDENTIALS_PATH", "") or "").strip()

        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
            return firebase_admin.initialize_app(cred)
        if cred_path:
            cred = credentials.Certificate(cred_path)
            return firebase_admin.initialize_app(cred)
        return firebase_admin.initialize_app()


def _stringify_data(data: dict | None) -> dict[str, str]:
    if not data:
        return {}
    return {str(k): "" if v is None else str(v) for k, v in data.items()}


def _is_permanent_token_error(exc: Exception) -> bool:
    if isinstance(exc, (messaging.UnregisteredError, messaging.SenderIdMismatchError)):
        return True
    if isinstance(exc, firebase_exceptions.InvalidArgumentError):
        msg = str(exc).lower()
        return "registration token" in msg or "requested entity was not found" in msg
    return False


class FirebasePushProvider(BasePushProvider):
    """
    Production Firebase Cloud Messaging (FCM) provider via firebase-admin.
    Supports batching up to 500 tokens per multicast request and identifies
    unregistered/invalid tokens for automatic cleanup.
    """

    def send_multicast(
        self,
        tokens: list[str],
        title: str,
        body: str = "",
        data: dict | None = None,
        badge: int | None = None,
    ) -> PushSendResult:
        if not tokens:
            return PushSendResult()

        app = get_firebase_app()
        str_data = _stringify_data(data)
        total_success = 0
        total_failure = 0
        invalid_tokens: list[str] = []

        apns_aps = messaging.Aps(sound="default", badge=badge)
        apns_config = messaging.APNSConfig(payload=messaging.APNSPayload(aps=apns_aps))
        android_config = messaging.AndroidConfig(
            priority="high",
            notification=messaging.AndroidNotification(
                channel_id="shaharvibe_default",
                sound="default",
            ),
        )

        for start in range(0, len(tokens), FCM_MAX_BATCH_SIZE):
            batch_tokens = tokens[start : start + FCM_MAX_BATCH_SIZE]
            message = messaging.MulticastMessage(
                tokens=batch_tokens,
                notification=messaging.Notification(title=title, body=body or ""),
                data=str_data,
                android=android_config,
                apns=apns_config,
            )
            batch_resp = messaging.send_each_for_multicast(message, app=app)
            total_success += batch_resp.success_count
            total_failure += batch_resp.failure_count

            for idx, send_resp in enumerate(batch_resp.responses):
                if not send_resp.success and send_resp.exception is not None:
                    if _is_permanent_token_error(send_resp.exception):
                        invalid_tokens.append(batch_tokens[idx])
                    else:
                        logger.warning(
                            "FCM send error for token=%s: %s",
                            batch_tokens[idx][:16],
                            send_resp.exception,
                        )

        return PushSendResult(
            success_count=total_success,
            failure_count=total_failure,
            invalid_tokens=invalid_tokens,
        )

    def send_to_topic(
        self,
        topic: str,
        title: str,
        body: str = "",
        data: dict | None = None,
    ) -> str | None:
        app = get_firebase_app()
        message = messaging.Message(
            topic=topic,
            notification=messaging.Notification(title=title, body=body or ""),
            data=_stringify_data(data),
            android=messaging.AndroidConfig(priority="high"),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))
            ),
        )
        return messaging.send(message, app=app)


def get_push_provider() -> BasePushProvider:
    provider_path = getattr(
        settings, "PUSH_PROVIDER", "apps.notifications.providers.DevelopmentPushProvider",
    )
    provider_cls = import_string(provider_path)
    return provider_cls()
