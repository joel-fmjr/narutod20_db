from django.apps import AppConfig
from django.db.models.signals import post_save


def refresh_prerequisites(sender, created, raw, **kwargs):
    """A different base book changes which feats prerequisites refer to."""
    from .services.prerequisites import sync_catalog

    if not created and not raw:
        sync_catalog()


class FeatsConfig(AppConfig):
    name = 'apps.feats'

    def ready(self):
        # Core owns source books and must not depend on this app.
        post_save.connect(
            refresh_prerequisites,
            sender='core.SourceBook',
            dispatch_uid='feats.refresh_prerequisites',
        )
