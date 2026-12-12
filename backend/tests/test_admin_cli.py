from pathlib import Path
from unittest.mock import MagicMock

from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.cli import create_admin
from app.models import Base, User, UserRole


def test_admin_cli_creates_admin_with_mocked_getpass_and_never_prints_password(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    db_file = tmp_path / "admin_cli.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    secret_pw = "AdminSecretPass123!"
    monkeypatch.setattr(create_admin, "get_session_factory", lambda: SessionLocal)
    monkeypatch.setattr(create_admin, "getpass", lambda _prompt: secret_pw)

    exit_code = create_admin.main(
        ["--email", "Admin@Clinic.org", "--full-name", "Clinic Admin"]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "admin@clinic.org" in captured.out
    assert secret_pw not in captured.out
    assert secret_pw not in captured.err

    with SessionLocal() as db:
        admin = db.execute(
            select(User).where(User.email == "admin@clinic.org")
        ).scalar_one()
        assert admin.role == UserRole.ADMIN.value
        assert admin.password_hash.startswith("$argon2id$")

    # Duplicate email must be refused
    dup_exit = create_admin.main(
        ["--email", "admin@clinic.org", "--full-name", "Duplicate Admin"]
    )
    assert dup_exit == 1
    engine.dispose()


def test_admin_cli_handles_password_mismatch_and_db_failure_safely(
    monkeypatch,
    capsys,
) -> None:
    # Unconfigured database
    monkeypatch.setattr(create_admin, "get_session_factory", lambda: None)
    monkeypatch.setattr(create_admin, "getpass", lambda _prompt: "AdminSecretPass123!")
    assert (
        create_admin.main(["--email", "a@b.org", "--full-name", "Admin User"]) == 1
    )

    # Password mismatch
    responses = iter(["AdminSecretPass123!", "DifferentPass123!"])
    monkeypatch.setattr(create_admin, "getpass", lambda _prompt: next(responses))
    assert (
        create_admin.main(["--email", "a@b.org", "--full-name", "Admin User"]) == 1
    )
    err = capsys.readouterr().err
    assert "Passwords do not match" in err

    # Database connection failure
    mock_session = MagicMock()
    mock_session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("db down"))
    monkeypatch.setattr(create_admin, "get_session_factory", lambda: lambda: mock_session)
    monkeypatch.setattr(create_admin, "getpass", lambda _prompt: "AdminSecretPass123!")
    assert (
        create_admin.main(["--email", "a@b.org", "--full-name", "Admin User"]) == 1
    )
    err2 = capsys.readouterr().err
    assert "Database error creating admin account" in err2
    assert "AdminSecretPass123!" not in err2
