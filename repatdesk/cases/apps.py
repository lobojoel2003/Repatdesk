from django.apps import AppConfig


class CasesConfig(AppConfig):
    name = "repatdesk.cases"
    label = "cases"
    verbose_name = "Cases"

    def ready(self) -> None:
        from repatdesk.cases import signals  # noqa: F401
