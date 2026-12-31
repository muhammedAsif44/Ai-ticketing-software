"""What the live server needs: a first admin, and download links that use the
public address."""

from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import verify_password
from app.create_admin import create_admin
from app.models.enums import UserRole
from app.services import storage

PASSWORD = "a-long-test-password"


def test_create_admin(db: Session) -> None:
    user = create_admin(db, "Boss@Company.example", "The Boss", PASSWORD)
    assert user.role == UserRole.ADMIN
    assert user.password_hash and user.password_hash != PASSWORD
    assert verify_password(PASSWORD, user.password_hash)[0]
    with pytest.raises(ValueError, match="already exists"):
        create_admin(db, "boss@company.example", "Again", PASSWORD)


@pytest.mark.parametrize(
    ("email", "name", "password"),
    [
        ("not-an-email", "Name", PASSWORD),
        ("a@company.example", " ", PASSWORD),
        ("a@company.example", "Name", "short"),
    ],
)
def test_create_admin_refuses_bad_input(
    db: Session, email: str, name: str, password: str
) -> None:
    with pytest.raises(ValueError) as error:
        create_admin(db, email, name, password)
    assert password not in str(error.value)


@pytest.mark.parametrize("public", [None, "https://support.company.example"])
def test_download_links_use_the_public_address(
    monkeypatch: pytest.MonkeyPatch, public: str | None
) -> None:
    settings = get_settings().model_copy(
        update={
            "s3_endpoint_url": "http://seaweedfs:8333",
            "s3_public_url": public,
            "s3_access_key": "key",
            "s3_secret_key": "secret",
        }
    )
    monkeypatch.setattr(storage, "get_settings", lambda: settings)
    s3 = storage.S3Storage()
    url = urlsplit(s3.download_url("a/b", "x.txt", "text/plain", 60))
    assert url.netloc == ("support.company.example" if public else "seaweedfs:8333")
    assert "X-Amz-Signature" in parse_qs(url.query)
    # Uploads still go straight to the storage inside the server.
    assert s3.client.meta.endpoint_url == "http://seaweedfs:8333"
