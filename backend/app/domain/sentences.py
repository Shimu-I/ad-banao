"""Every sentence the server sends to a page: its code and its English text (P6-09, ADR 0063).

`say` makes a sentence. It is ordinary text, so it can be raised, stored and compared as such, and it still knows its
code and values. Answers of the API carry those as `words`, and the web app says the sentence in English or Bangla
(web/src/shared/i18n/locales). After a change here run `python -m app.cli messages --write`; the tests of both sides
fail while a sentence has no text in one of the languages.
"""

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any, Self

Words = dict[str, Any]
"""The code and the values of a sentence, as JSON: {"code": ..., "values": {...}}."""

SENTENCES: dict[str, str] = {
    "account.no_photo": "No profile photo",
    "account.only_admin": "You are the only admin. Make someone else an admin before deleting this account.",
    "account.shared_workspace": "Other people work in your workspace. Remove them before deleting this account.",
    "account.wrong_password": "That password is not right.",
    "ad.ai_background_missing": "The AI background is missing",
    "ad.ai_backgrounds_off": "AI backgrounds are not switched on for this site.",
    "ad.ai_no_opinion": (
        "The AI could not look at the ad right now (its free limit may be used). Your ad is not affected. "
        "Try again later."
    ),
    "ad.ai_opinion_off": "AI opinions are not switched on for this site.",
    "ad.ai_cannot_write": (
        "The AI could not write new text right now (it may not be set up, or its free limit is used). Your "
        "text is unchanged."
    ),
    "ad.approve_before_download": "Approve the ad before downloading it. Any edit needs a new approval.",
    "ad.changed_while_drawn": "This ad was changed while it was being drawn. Reload it and try again.",
    "ad.check_before_approval": "Check the ad first. Only an ad whose latest check passed can be approved.",
    "ad.check_first": "Check the ad first.",
    "ad.choose_other_background": "The AI background is missing. Choose another background.",
    "ad.cutout_missing": "The photo without its background is missing. Show the original photo again.",
    "ad.design_unknown": "The design of this ad is not known. Make the ad again.",
    "ad.field_empty": "{field} cannot be empty",
    "ad.new_photo": "The product has a new photo. Create the ad again to use it.",
    "ad.no_ai_background": "This ad has no AI background",
    "ad.no_cutout": "The background of this photo was not removed yet.",
    "ad.no_design_to_check": "This ad has no saved design and cannot be checked",
    "ad.no_design_to_edit": "This ad has no saved design and cannot be edited",
    "ad.no_price": "The product has no price. Add the price first.",
    "ad.not_checked_yet": "This ad has not been checked yet",
    "ad.not_drawn": "The ad could not be drawn. Open it and save it again.",
    "ad.photo_missing": "The product photo is missing. Add the photo again.",
    "ad.picture_missing": "The picture of this ad is missing",
    "ad.product_needs": "The product is not ready for an ad. {problems}",
    "ad.product_not_ready": "The product is not ready for an ad.",
    "ad.read_new_picture": "The ad was changed meanwhile. Read its new picture.",
    "ad.unknown_background": "Unknown background {name!r}. Choose one of: {choices}.",
    "ad.unknown_colours": "Unknown colour set {name!r}. Choose one of: {choices}.",
    "ad.unknown_mood": "Choose one of the listed moods.",
    "ad.unknown_size": "Unknown size {name!r}. Choose one of: {choices}.",
    "ad.unknown_words": "This ad has no words called: {names}.",
    "ad.version_already_shown": "The ad already shows this version.",
    "ad.words_not_read_back": "The words were not read back out of the finished picture (OCR) yet.",
    "admin.dates_mixed_up": "The start date must not be after the end date.",
    "admin.last_admin": "This is the last active admin. Make another admin first.",
    "admin.nothing_to_change": "Nothing to change.",
    "admin.own_account": "You cannot suspend your own account.",
    "admin.own_role": "You cannot change your own role. Ask another admin.",
    "admin.pick_dates": "Pick a start and an end date.",
    "admin.secret_is_password": "The secret word must be different from the password.",
    "admin.secret_long": "The secret word must be at most {most} characters.",
    "admin.secret_short": "The secret word must be at least {least} characters.",
    "admin.too_many_days": "Pick at most {most} days.",
    "admin.unknown_event": "Unknown event type.",
    "admin.unknown_period": "Unknown period.",
    "admin.unknown_role": "Unknown role.",
    "admin.unknown_sort": "Unknown sort column.",
    "auth.account_suspended": "This account has been suspended.",
    "auth.admin_sign_in_required": "Admin sign-in required.",
    "auth.admins_only": "Admins only.",
    "auth.already_confirmed": "This email is already confirmed.",
    "auth.code_expired": "This code has expired. Ask for a new one.",
    "auth.code_locked": "Too many wrong tries. Ask for a new code.",
    "auth.code_wait": "Please wait {seconds} seconds before asking for another code.",
    "auth.code_wrong": "That code is not right.",
    "auth.codes_used_up": "You asked for five codes today. Try again tomorrow.",
    "auth.confirm_email_first": "Confirm your email first. We sent you a 6-digit code.",
    "auth.disposable_email": "Use a permanent email address; temporary inboxes cannot sign up.",
    "auth.email_not_sent": "We could not send the email. Try again in a minute.",
    "auth.email_not_set_up": "Email is not set up on this server yet.",
    "auth.email_taken": "An account with this email already exists.",
    "auth.email_typo": "Check the email domain: did you mean the suggested one?",
    "auth.invalid_email": "Enter a valid email address.",
    "auth.not_signed_in": "Not signed in",
    "auth.reset_link_invalid": "This reset link has expired or was already used. Ask for a new one.",
    "auth.reset_sent": (
        "If an account uses this address, we emailed a link to set a new password. It works for 30 minutes."
    ),
    "auth.session_expired": "Session expired. Sign in again.",
    "auth.signup_expired": "This sign-up has expired. Fill in the form again.",
    "auth.special_use_domain": "This email domain is reserved and cannot receive mail.",
    "auth.suspended": "This account has been suspended. Contact support.",
    "auth.undeliverable_domain": "This email domain cannot receive mail. Check the address.",
    "auth.wrong_admin_sign_in": "Incorrect email, password or secret word.",
    "auth.wrong_current_password": "Current password is incorrect.",
    "auth.wrong_sign_in": "Incorrect email or password.",
    "backup.changed_meanwhile": (
        "Your brands were changed while the backup was being added. Nothing was added; try again."
    ),
    "backup.entry_too_large": "That backup holds a file that is too large.",
    "backup.file_too_large": "That file is too large to be a backup.",
    "backup.not_a_zip": "That is not a ZIP file.",
    "backup.not_ours": "That ZIP is not an AdBanao backup.",
    "backup.not_readable": "That backup is not readable.",
    "backup.too_large": "That backup is too large.",
    "brand.archived": "Brand is archived; restore it first",
    "brand.name_taken": "A brand with this name already exists",
    "brand.no_logo": "This brand has no logo",
    "brand.whatsapp_incomplete": (
        "Write the whole WhatsApp number, such as 01711-223344, or with + and the country code for another country."
    ),
    "brand.word_in_both_lists": "{phrase!r} cannot be both a word to use and a word to avoid.",
    "brief.ages_mixed_up": "the youngest age cannot be above the oldest",
    "brief.archived": "Brief is archived; restore it first",
    "brief.audience_archived": "Audience is archived; restore it first",
    "brief.audience_name_taken": "An audience with this name already exists",
    "brief.festival_missing": "Festival shoppers need a festival: choose the occasion.",
    "brief.offer_missing": "Say what the offer is: give the product an old price, or describe the offer in words.",
    "brief.offer_over": "the offer is already over on this day",
    "brief.segment_or_audience": "choose a segment or an audience, not both",
    "cutout.no_clear_background": "This picture has no clear background.",
    "cutout.no_product": "No product was found in this photo.",
    "cutout.none": "The background of this photo was not removed",
    "cutout.nothing_removed": "No background was found in this photo.",
    "cutout.other_photo": "The product has another photo now. Remove the background again.",
    "cutout.wrong_shape": "This cut-out was made from another photo.",
    "discount.fits": "claimed {claimed}% matches actual {real}%",
    "discount.real": "discount is {real}%",
    "discount.wrong": "claimed {claimed}% off but the real discount is {real}%",
    "form.currency_conflict": "currency conflict: {names}",
    "form.currency_not_text": "currency must be text, such as BDT",
    "form.currency_null": "currency cannot be null",
    "form.currency_unknown": "unsupported currency; use one of {choices}",
    "form.field_problem": "{field}: {problem}",
    "form.invalid": "Some of what was sent is not valid.",
    "form.item_too_long": "each {label} must be at most {most} characters",
    "form.language_unknown": "language must be en or bn",
    "form.name_blank": "name cannot be blank",
    "form.name_empty": "Name cannot be empty.",
    "form.name_required": "Name is required.",
    "form.name_too_long": "name must be at most {most} characters",
    "form.not_a_colour": "{written!r} is not a hex color such as #1A2B3C",
    "form.not_above_zero": "must be greater than zero",
    "form.not_our_page": "The request did not come from this site's own page. Reload the page and try again.",
    "form.nul": "Remove the NUL character.",
    "form.null": "cannot be null",
    "form.null_list": "cannot be null; send an empty list to clear",
    "form.null_object": "cannot be null; send an empty object to clear",
    "form.piece_twice": "each piece may be named once",
    "form.price_not_exact": "{field} must be an exact amount, not a '{label}' price",
    "form.request_too_large": "The request is larger than {most} MB.",
    "form.spec_name_length": "spec names must be 1-{most} characters",
    "form.spec_value_too_long": "spec values must be at most {most} characters",
    "form.too_many_colours": "at most {most} colors are allowed",
    "form.too_many_items": "at most {most} {label}s are allowed",
    "form.too_many_specs": "at most {most} specs are allowed",
    "form.too_many_traits": "at most {most} traits are allowed",
    "form.unknown_rules": "unknown rules: {names}",
    "form.wrong_cursor": "This is not a cursor from this list.",
    "http.400": "Bad Request",
    "http.404": "Not Found",
    "http.405": "Method Not Allowed",
    "image.animated": "The image is animated; only the first frame is used.",
    "image.cmyk": "CMYK image: colors may shift when shown on screen.",
    "image.damaged": "The image file is damaged or incomplete.",
    "image.duplicate": "The same photo is already used by product #{id} ({name}).",
    "image.empty": "The uploaded file is empty.",
    "image.extreme_shape": "The image is very wide or very tall and may be cropped by ad templates.",
    "image.inappropriate": (
        "This photo was not accepted because it looks adult or disturbing. Please choose a different photo."
    ),
    "image.low_resolution": "The image is {width}x{height}; at least {least}px on the short side is recommended.",
    "image.not_readable": "The file is not a readable image.",
    "image.not_screened": (
        "The photo could not be checked for inappropriate content right now. It was saved; please make sure "
        "it is suitable."
    ),
    "image.too_large": "The image is larger than {most} MB.",
    "image.too_many_pixels": "The image has too many pixels.",
    "image.too_many_pixels_of": "The image is {width}x{height}; the limit is {most} megapixels.",
    "image.too_small": "The image is {width}x{height}; it must be at least {least}px on the short side.",
    "image.transparent": "The image has a transparent background; the template background will show through.",
    "image.turned": "The photo carries a rotation flag; check it appears the right way up.",
    "image.unsupported": "{format} images are not supported. Use JPEG, PNG or WebP.",
    "image.unsupported_unnamed": "This kind of image is not supported. Use JPEG, PNG or WebP.",
    "invalid.choice": "Choose one of the listed options.",
    "invalid.date": "Write a date, such as 2027-01-31.",
    "invalid.greater_than": "Use a number above {gt}.",
    "invalid.greater_than_equal": "Use {ge} or more.",
    "invalid.less_than": "Use a number below {lt}.",
    "invalid.less_than_equal": "Use {le} or less.",
    "invalid.missing": "Fill this in.",
    "invalid.number": "Write a number.",
    "invalid.pattern": "This is not written the right way.",
    "invalid.string_too_long": "Use at most {max_length} characters.",
    "invalid.string_too_short": "Use at least {min_length} characters.",
    "invalid.text": "Write this as text.",
    "invalid.too_long": "Give at most {max_length}.",
    "invalid.too_short": "Give at least {min_length}.",
    "invalid.unknown_field": "This field is not known.",
    "limit.ad_variants": "You have made {limit} sets of suggested ads today. Please try again tomorrow.",
    "limit.ai_backgrounds": "You have made {limit} AI backgrounds today. Please try again tomorrow.",
    "limit.reports": "You have sent many reports today. We will look at them. Try again tomorrow.",
    "limit.too_many_tries": "Too many tries. Please wait {seconds} seconds and try again.",
    "missing.ad": "Ad not found",
    "missing.audience": "Audience not found",
    "missing.background": "Background not found",
    "missing.brand": "Brand not found",
    "missing.brief": "Brief not found",
    "missing.job": "Job not found",
    "missing.message": "No message for this address",
    "missing.notification": "Notification not found.",
    "missing.product": "Product not found",
    "missing.report": "Report not found.",
    "missing.user": "User not found",
    "missing.version": "Version not found",
    "missing.workspace": "Workspace not found",
    "notice.new_report": "New problem report",
    "notice.new_signup": "New sign-up",
    "notice.report_looked_at": "We looked at your problem report",
    "notice.report_thanks": "Thank you. We have looked into it.",
    "notice.signup_body": "{name} ({email}) just joined.",
    "painter.failed": "The AI picture service could not make it (error {status}).",
    "painter.key_refused": "The AI picture service refused the key. The site owner needs to check it.",
    "painter.no_answer": "The AI picture service did not answer. Please try again.",
    "painter.unexpected": "The AI picture service sent something unexpected. Please try again.",
    "painter.used_up": "The free AI allowance for today is used up. Please try again tomorrow.",
    "password.common": "This is one of the most common passwords, so it is easy to guess. Choose a different one.",
    "password.is_email": "Password must not be the same as your email.",
    "password.long": "Password must be at most {most} characters.",
    "password.only_numbers": "Password is only numbers, which is easy to guess. Add some letters.",
    "password.repeats": "Password repeats too few characters to be safe. Mix letters and numbers.",
    "password.short": "Password must be at least {least} characters.",
    "percent.none": "no percentage found in {written!r}",
    "percent.not_a_number": "percentage is not a number",
    "percent.out_of_range": "percentage must be between 0 and 100",
    "percent.several": "more than one percentage in {written!r}",
    "percent.wrong_type": "percentage must be a number or text",
    "price.ambiguous_comma": (
        "{written!r} is ambiguous: a comma followed by 1-2 digits could be a decimal comma. Write it with a "
        "dot, for example 12.99"
    ),
    "price.before_not_higher": "the original price must be higher than the sale price",
    "price.before_zero": "original price must be greater than zero",
    "price.empty": "price is empty",
    "price.infinite": "price is infinite",
    "price.missing": "price is missing",
    "price.nan": "price is not a number (NaN)",
    "price.not_a_number": "price is not a number",
    "price.not_true_or_false": "price must be a number or text, not true or false",
    "price.sale_higher": "sale price is higher than the original price",
    "price.too_large": "price is too large",
    "price.too_many_decimals": "price has more than 2 decimal places",
    "price.two_currencies": "more than one currency in the price",
    "price.unreadable": "cannot read a price from {written!r}",
    "price.wrong_type": "price must be a number or text",
    "product.archived": "Product is archived; restore it first",
    "product.name_taken": "This brand already has a product with this name",
    "product.no_photo": "This product has no photo",
    "product.not_ready_for_text": "The product is not ready for text generation.",
    "profile.archived": "This product is archived.",
    "profile.before_lower": "The original price is lower than the sale price.",
    "profile.brand_archived": "The brand is archived.",
    "profile.instruction": (
        "The {field} contains text that looks like an instruction to the AI ({phrase!r}). Please review it."
    ),
    "profile.long_description": "The description is over {most} characters; the generator may ignore parts of it.",
    "profile.missing_name": "The product has no name.",
    "profile.missing_price": "The product has no price, so prices in ads cannot be checked.",
    "profile.no_brand": "The product has no brand.",
    "profile.no_claims": "No allowed claims: any benefit claim in an ad will be flagged as unsupported.",
    "profile.no_colors": "The brand has no colors, so color consistency cannot be checked.",
    "profile.no_description": "No description: generated ad text will be generic.",
    "profile.no_discount": "The original price equals the sale price, so there is no discount to advertise.",
    "profile.no_features": "No key features: generated text will be generic. Add two or three selling points.",
    "profile.no_logo": "The brand has no logo, so logo placement cannot be checked.",
    "profile.no_photo": "No product photo: a visual ad cannot be created.",
    "profile.no_unit": "No unit or pack size: size mentions in ads cannot be checked.",
    "profile.price_zero": "The price must be greater than zero.",
    "report.too_short": "Tell us a little more about the problem.",
    "server.database_down": "Database unavailable",
    "server.not_ready": "Not ready",
    "server.job_error": "Something went wrong on our side. Please try again.",
    "server.error": "Something went wrong on our side. If you ask for help, quote the request id.",
    "text.inappropriate": (
        "Please remove the rude or inappropriate word(s) {found} from the {where}. AdBanao ads must be "
        "suitable for everyone."
    ),
    "text.inappropriate_language": "The {field} contains inappropriate language ({found!r}).",
    "text.invented_contact": "The {field} contains a link or email address that was not entered.",
    "text.invented_number": "The {field} mentions {found}, which is not in the product details.",
    "text.invented_phone": "The {field} contains a phone-like number that was not entered.",
    "text.risky_claim": "The {field} makes a claim ({found!r}) that the product details do not support.",
    "text.wrong_currency": "The {field} uses {found!r}, but the product price is in {currency}.",
    "unit.empty": "unit is empty",
    "unit.multipack": "{written!r} looks like a multi-pack, which is not supported yet",
    "unit.not_whole": "a piece count must be a whole number",
    "unit.unknown": "unknown unit {name!r} in {written!r}",
    "unit.unreadable": "cannot read a unit from {written!r}; use a form like 500g or 1 L",
    "unit.zero": "unit amount must be greater than zero",
    "variants.gone": "These suggestions are gone. They are kept for a day; ask for new ones.",
    "workspace.name_one": "You belong to several workspaces. Name one in the X-Workspace header.",
    "workspace.read_only": "You can look at this workspace, but not change it.",
}
"""Each code with its English text; what stands in braces is filled in with the values."""

FINDINGS: dict[str, list[str]] = {
    "claims_ok": [],
    "invented_number": ["field", "found"],
    "wrong_currency": ["field", "found"],
    "risky_claim": ["field", "found"],
    "inappropriate_language": ["field", "found"],
    "invented_contact": ["field", "found"],
    "brand_ok": ["brand"],
    "brand_differs": ["on_ad", "brand"],
    "contact_differs": ["on_ad"],
    "logo_ok": [],
    "logo_missing": [],
    "logo_replaced": [],
    "logo_lost": [],
    "logo_damaged": [],
    "photo_ok": [],
    "cutout_ok": [],
    "photo_none": [],
    "photo_replaced": [],
    "cutout_replaced": [],
    "photo_missing": [],
    "photo_unreadable": [],
    "product_ok": [],
    "product_changed": [],
    "picture_missing": [],
    "picture_old": [],
    "product_hidden": [],
    "price_ok": ["price"],
    "price_unknown": [],
    "price_differs": ["differences"],
    "discount_ok": [],
    "no_saving": [],
    "discount_wrong": ["field", "said", "real"],
    "offer_ok": ["last_day"],
    "offer_over": ["last_day"],
    "picture_unknown": [],
    "contrast_ok": [],
    "contrast_low": ["pieces"],
    "size_ok": [],
    "size_small": ["pieces"],
    "background_calm": [],
    "background_busy": ["pieces"],
    "product_free": [],
    "product_covered": ["pieces"],
    "zone_ok": [],
    "zone_left": ["pieces"],
    "share_ok": [],
    "share_high": ["percent", "most"],
    "read_ok": [],
    "read_nothing": [],
    "read_differs": ["pieces"],
    "tone_fit_ok": ["score", "note_en", "note_bn"],
    "tone_fit_low": ["score", "note_en", "note_bn"],
    "focal_point_ok": ["score", "note_en", "note_bn"],
    "focal_point_low": ["score", "note_en", "note_bn"],
    "clutter_ok": ["score", "note_en", "note_bn"],
    "clutter_low": ["score", "note_en", "note_bn"],
    "audience_fit_ok": ["score", "note_en", "note_bn"],
    "audience_fit_low": ["score", "note_en", "note_bn"],
}
"""The codes of the check results (app/verification/rules) with the values that a page may put into its text."""

NO_ADVICE = (
    "claims_ok",
    "brand_ok",
    "logo_ok",
    "photo_ok",
    "cutout_ok",
    "photo_none",
    "product_ok",
    "price_ok",
    "discount_ok",
    "offer_ok",
    "contrast_ok",
    "size_ok",
    "background_calm",
    "product_free",
    "zone_ok",
    "share_ok",
    "read_ok",
    "tone_fit_ok",
    "focal_point_ok",
    "clutter_ok",
    "audience_fit_ok",
)
"""The findings that come without advice; every other one has a second text that says what to do."""

PARTS = (
    "headline",
    "tagline",
    "description",
    "cta",
    "price",
    "original_price",
    "unit",
    "badge",
    "button",
    "contact",
    "brand",
    "extra text",
    "text",
    "ad text",
    "post text",
    "brand details",
    "product details",
    "audience",
    "brief",
    "size",
    "template",
    "language",
    "cutout",
    "name",
    "currency",
    "font",
    "phrase",
    "claim",
    "feature",
    "interest",
    "from",
    "up to",
)
"""Names of things that can be a value (`field`, `where`, `label`, `pieces`), which a page translates as well."""


class Said(str):
    """A sentence of SENTENCES that is filled in. It is made by `say`."""

    code: str
    values: dict[str, Any]

    def __new__(cls, text: str, code: str = "", values: Mapping[str, Any] | None = None) -> Self:
        """Keep the code and the values next to the text."""
        said = super().__new__(cls, text)
        said.code, said.values = code, dict(values or {})
        return said

    def __str__(self) -> Self:
        """Itself, so that str(error) does not lose the code."""
        return self


class SaidError(Exception):
    """A failure the person can be told about, in a sentence made by `say`."""

    def __init__(self, message: Said) -> None:
        """Keep the sentence with its code."""
        super().__init__(message)
        self.message = message


def say(code: str, **values: object) -> Said:
    """The sentence with this code.

    Args:
        code: A key of SENTENCES.
        **values: What its text mentions: text, numbers, dates, lists of text, or other sentences.

    Raises:
        KeyError: There is no such sentence, or a value is missing.
    """
    shown = {name: _shown(value) for name, value in values.items()}
    return Said(SENTENCES[code].format(**shown), code, {name: _stored(value) for name, value in values.items()})


def words_of(text: object) -> Words | None:
    """The code and values of a sentence made by `say`; None for any other text."""
    return {"code": text.code, "values": text.values} if isinstance(text, Said) and text.code else None


def _shown(value: object) -> object:
    if isinstance(value, list):
        return (" " if any(isinstance(one, Said) for one in value) else ", ").join(str(_shown(one)) for one in value)
    return _stored(value) if not isinstance(value, Said) else value


def _stored(value: object) -> object:
    """The value as JSON can hold it."""
    if isinstance(value, list):
        return [_stored(one) for one in value]
    if isinstance(value, Said):
        return words_of(value)
    if isinstance(value, Decimal):
        return f"{value:f}"
    return value.isoformat() if isinstance(value, date) else value
