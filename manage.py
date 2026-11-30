#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys

from settings.conf import ENV_ID


def main() -> None:
    """Run administrative tasks."""
    assert ENV_ID, "Environmental value is not set"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"settings.env.{ENV_ID}")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("Couldn't import Django. Is the virtual environment active?") from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()

