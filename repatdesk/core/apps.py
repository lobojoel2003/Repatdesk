from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "repatdesk.core"
    label = "core"
    verbose_name = "Office"

    def ready(self) -> None:
        from repatdesk.core import checks, signals  # noqa: F401

        signals.connect_audit_signals()
