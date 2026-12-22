import os
import sys


def main():
    if not os.environ.get("RENDER"):
        raise RuntimeError(
            "This startup script is intended for Render only."
        )

    os.environ["DJANGO_SETTINGS_MODULE"] = "config.cloud_settings"

    import django
    django.setup()

    from django.conf import settings
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.db import connections
    from operations.models import Profile
    from operations.services import add_user

    # Ensure we are using the Neon cloud database
    db = settings.DATABASES["default"]

    if (
        db["ENGINE"] != "django.db.backends.postgresql"
        or not db["HOST"].endswith(".neon.tech")
    ):
        raise RuntimeError("Expected a Neon PostgreSQL database.")

    # Initialize database tables and practice data
    call_command("migrate", interactive=False)
    call_command("seed_pilot")
    call_command("configure_three_shop_pilot")

    # Create the first ERP administrator securely
    User = get_user_model()

    if not User.objects.exists():
        username = os.environ.get(
            "NEXORA_BOOTSTRAP_USERNAME", ""
        )
        password = os.environ.get(
            "NEXORA_BOOTSTRAP_PASSWORD", ""
        )

        if not username or not password:
            raise RuntimeError(
                "Set cloud administrator credentials in Render."
            )

        add_user(
            username=username,
            password=password,
            role="ADMIN",
            initial=True
        )

        print("Cloud administrator created.")

    elif not Profile.objects.filter(
        role="ADMIN", user__is_active=True
    ).exists():
        raise RuntimeError("No active ERP administrator exists.")

    # Do not pass bootstrap passwords to the web server process
    os.environ.pop("NEXORA_BOOTSTRAP_PASSWORD", None)
    os.environ.pop("NEXORA_BOOTSTRAP_USERNAME", None)

    connections.close_all()

    # Start production web server
    port = os.environ.get("PORT", "10000")

    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "gunicorn",
            "config.wsgi:application",
            "--bind",
            f"0.0.0.0:{port}",
            "--workers",
            "1",
            "--threads",
            "2",
            "--timeout",
            "120",
        ]
    )


if __name__ == "__main__":
    main()