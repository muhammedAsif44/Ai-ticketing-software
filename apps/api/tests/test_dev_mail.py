"""The dev mail tool: a brand-new customer email, as a mail app would send it."""

from app import dev_mail
from app.core.config import get_settings


def test_new_email_goes_from_the_customer_to_support() -> None:
    message = dev_mail.new_email("john@acme.example", "Printer broken", "It stopped.")

    assert message["From"] == "john@acme.example"
    assert message["To"] == get_settings().support_email
    assert message["Subject"] == "Printer broken"
    assert message.get_content().strip() == "It stopped."


def test_new_email_starts_a_new_thread() -> None:
    first = dev_mail.new_email("john@acme.example", "Hello", "Hi")
    second = dev_mail.new_email("john@acme.example", "Hello", "Hi")

    assert first["In-Reply-To"] is None
    assert str(first["Message-ID"]).endswith("@customer.example>")
    assert first["Message-ID"] != second["Message-ID"]
