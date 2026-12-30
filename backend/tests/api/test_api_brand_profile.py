"""The brand profile through the API: save, change, refuse, and the colours of a logo (P5-06).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (API-BRAND-006 to 009).
"""

import io

import pytest
from PIL import Image

BRANDS = "/api/v1/brands"
RUDE = "f" + "uck"  # a word on the moderation list, split so this file does not spell it
PROFILE = {
    "vision": "Pure food for every home",
    "style_text": "Calm, with much space and natural light",
    "traits": ["premium", "traditional"],
    "type_pair": "warm",
    "words_always": ["cold pressed", "Pure"],
    "words_never": ["cheap"],
    "whatsapp": "+8801711223344",
    "page_name": "Shonar Gram",
    "delivery_area": "All of Dhaka",
}
EMPTY = {name: [] if isinstance(value, list) else None for name, value in PROFILE.items()}


def _logo(colour="#C8102E", side=128):
    out = io.BytesIO()
    Image.new("RGB", (side, side), colour).save(out, "PNG")
    return {"file": ("logo.png", out.getvalue(), "image/png")}


def _profile(brand):
    return {name: brand[name] for name in PROFILE}


def test_a_profile_is_saved_and_read_back(user_a):
    made = user_a.client.post(BRANDS, json={"name": "Shonar", **PROFILE, "whatsapp": "01711-223344"})
    read = user_a.client.get(f"{BRANDS}/{made.json()['id']}")
    listed = user_a.client.get(BRANDS).json()["items"]

    assert made.status_code == 201, made.text
    assert _profile(made.json()) == _profile(read.json()) == PROFILE
    assert made.json() in listed


def test_a_brand_without_a_profile_has_an_empty_one(user_a):
    assert _profile(user_a.client.post(BRANDS, json={"name": "Shonar"}).json()) == EMPTY


def test_a_change_touches_only_what_was_sent(user_a):
    path = f"{BRANDS}/{user_a.client.post(BRANDS, json={'name': 'Shonar', **PROFILE}).json()['id']}"

    changed = user_a.client.patch(path, json={"traits": ["bold", "premium"], "words_never": [], "vision": None})

    expected = {**PROFILE, "traits": ["premium", "bold"], "words_never": [], "vision": None}
    assert changed.status_code == 200, changed.text
    assert _profile(changed.json()) == _profile(user_a.client.get(path).json()) == expected


def test_the_palette_is_the_first_five_colours(user_a):
    main, other = ["#111111", "#222222", "#333333"], ["#222222", "#444444", "#555555", "#666666"]

    made = user_a.client.post(BRANDS, json={"name": "Shonar", "primary_colors": main, "secondary_colors": other})

    assert made.json()["palette"] == ["#111111", "#222222", "#333333", "#444444", "#555555"]


def test_a_phrase_cannot_be_wanted_and_forbidden(user_a):
    both = user_a.client.post(BRANDS, json={"name": "Shonar", "words_always": ["Pure"], "words_never": ["pure"]})
    brand_id = user_a.client.post(BRANDS, json={"name": "Shonar", "words_always": ["Pure"]}).json()["id"]
    later = user_a.client.patch(f"{BRANDS}/{brand_id}", json={"words_never": ["PURE"]})
    moved = user_a.client.patch(f"{BRANDS}/{brand_id}", json={"words_never": ["Pure"], "words_always": []})

    assert (both.status_code, later.status_code, moved.status_code) == (422, 422, 200)
    assert (moved.json()["words_always"], moved.json()["words_never"]) == ([], ["Pure"])


@pytest.mark.parametrize("field", ["vision", "style_text", "page_name", "delivery_area", "words_always"])
def test_rude_words_are_refused(user_a, field):
    value = [RUDE] if field == "words_always" else RUDE

    answer = user_a.client.patch(f"{BRANDS}/{user_a.brand['id']}", json={field: value})

    assert answer.status_code == 422
    assert answer.json()["error"]["code"] == "inappropriate_text"


def test_a_brand_may_forbid_a_rude_word(user_a):
    answer = user_a.client.patch(f"{BRANDS}/{user_a.brand['id']}", json={"words_never": [RUDE]})

    assert answer.status_code == 200
    assert answer.json()["words_never"] == [RUDE]


def test_a_wrong_number_names_its_field(user_a):
    answer = user_a.client.patch(f"{BRANDS}/{user_a.brand['id']}", json={"whatsapp": "12345"})

    assert answer.status_code == 422
    assert [problem["loc"][-1] for problem in answer.json()["error"]["details"]] == ["whatsapp"]


def test_the_colours_of_a_logo_before_and_after_it_is_saved(user_a):
    path = f"{BRANDS}/{user_a.client.post(BRANDS, json={'name': 'Shonar'}).json()['id']}/logo"

    none = user_a.client.get(f"{path}/colors")
    chosen = user_a.client.post(f"{BRANDS}/logo-colors", files=_logo())
    still_none = user_a.client.get(path)
    user_a.client.post(path, files=_logo())
    saved = user_a.client.get(f"{path}/colors")

    assert (none.status_code, still_none.status_code) == (404, 404)
    assert chosen.json() == saved.json() == {"colors": ["#C8102E"]}


def test_a_file_that_is_no_logo_has_no_colours(user_a):
    text = user_a.client.post(f"{BRANDS}/logo-colors", files={"file": ("a.png", b"text", "image/png")})
    tiny = user_a.client.post(f"{BRANDS}/logo-colors", files=_logo(side=63))

    assert (text.status_code, text.json()["error"]["code"]) == (422, "not_an_image")
    assert (tiny.status_code, tiny.json()["error"]["code"]) == (422, "too_small")


def test_another_persons_logo_is_not_found(user_a, user_b):
    path = f"{BRANDS}/{user_a.brand['id']}/logo"
    user_a.client.post(path, files=_logo())

    assert user_a.client.get(f"{path}/colors").status_code == 200
    assert user_b.client.get(f"{path}/colors").status_code == 404
