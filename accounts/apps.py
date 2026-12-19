from django.apps import AppConfig


def _configure_sqlite_connection(sender, connection, **kwargs):
    if connection.vendor != 'sqlite':
        return
    # Enable WAL mode, faster fsync, larger page cache, and in-memory temp tables
    with connection.cursor() as cursor:
        cursor.execute('PRAGMA journal_mode=WAL;')
        cursor.execute('PRAGMA synchronous=NORMAL;')
        cursor.execute('PRAGMA cache_size=-16000;')
        cursor.execute('PRAGMA temp_store=MEMORY;')
        cursor.execute('PRAGMA busy_timeout=5000;')


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        from django.db.backends.signals import connection_created
        from django.db.models.signals import post_save
        from accounts.context_processors import invalidate_brand_cache

        connection_created.connect(_configure_sqlite_connection, dispatch_uid='rodz_sqlite_pragmas')

        # Automatically clear cached site singletons whenever admin updates them
        try:
            from content_hub.models import ContactInfo, AboutContent
            from wallet.models import SystemWallet
            for model_cls in (ContactInfo, AboutContent, SystemWallet):
                post_save.connect(
                    invalidate_brand_cache,
                    sender=model_cls,
                    dispatch_uid=f'rodz_invalidate_{model_cls.__name__}',
                )
        except Exception:
            pass
