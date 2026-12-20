import pytest

from app.domain import mail_templates


@pytest.mark.tc("IT-MAIL-001")
def test_the_code_email_carries_the_code_in_every_part():
    subject, text, html = mail_templates.signup_code_email("123456", 10)

    assert "123456" in subject
    assert "123456" in text
    assert "123456" in html
    assert "10 minutes" in html


@pytest.mark.tc("IT-MAIL-001")
def test_the_logo_shows_even_when_the_mail_app_blocks_pictures():
    # Gmail hides remote pictures in Spam (and until "Display images" elsewhere), which left an empty box.
    # The mark is drawn with a coloured cell and text, so there is nothing to fetch or block.
    _, _, html = mail_templates.signup_code_email("123456", 10)

    assert "<img" not in html
    assert "http://" not in html  # nothing remote to load, and no links
    assert "https://" not in html
    assert mail_templates.LOGO_MARK in html
    assert f'bgcolor="{mail_templates.GREEN}"' in mail_templates.LOGO_MARK
    assert ">a.</td>" in mail_templates.LOGO_MARK
    assert "AdBanao" in html  # the word mark beside it


@pytest.mark.tc("IT-MAIL-001")
def test_the_code_is_escaped_in_the_html():
    _, _, html = mail_templates.signup_code_email("<b>1</b>", 10)
    assert "<b>1</b>" not in html
