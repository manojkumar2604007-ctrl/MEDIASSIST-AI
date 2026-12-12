"""Convenience entrypoint wrapper for administrator account provisioning."""

from app.cli.create_admin import main

if __name__ == "__main__":
    raise SystemExit(main())
