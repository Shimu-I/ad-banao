import pytest

from app.domain import mail_templates


@pytest.mark.tc("IT-MAIL-001")
def test_the_code_email_shows_the_logo_only_when_given_an_address():
    subject, text, with_logo = mail_templates.signup_code_email(
        "123456", 10, "https://adbanao.example/assets/img/email-logo.png"
    )
    _, _, without = mail_templates.signup_code_email("123456", 10)

    assert "123456" in subject
    assert "123456" in text
    assert 'src="https://adbanao.example/assets/img/email-logo.png"' in with_logo
    assert "<img" not in without
    assert "AdBanao" in without  # the text header stays when pictures are blocked or missing


@pytest.mark.tc("IT-MAIL-001")
def test_the_logo_address_cannot_break_out_of_the_attribute():
    _, _, html = mail_templates.signup_code_email("123456", 10, 'https://x.example/"><script>alert(1)</script>')
    assert "<script>" not in html
