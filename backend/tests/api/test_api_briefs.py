"""Audiences and briefs through the API: save, change, refuse, archive, and a draft from free words (P5-07).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (API-AUDIENCE-001 and 002, API-BRIEF-001 to 005).
"""

import json
from dataclasses import replace

import pytest

from app.ai.router import AiRouter, AiTask
from app.domain.generation import ProviderError
from tests.support.fakes import ScriptedProvider

AUDIENCES = "/api/v1/audiences"
BRIEFS = "/api/v1/briefs"
DRAFT = f"{BRIEFS}/draft"
RUDE = "f" + "uck"  # a word on the moderation list, split so this file does not spell it
MOTHERS = {
    "name": "Mothers in Dhaka",
    "age_min": 25,
    "age_max": 40,
    "gender_focus": "women",
    "location_type": "major_city",
    "language": "bn",
    "reading_level": "simple",
    "spending": "mid",
    "interests": ["baby", "home"],
}
DEFAULTS = {
    "segment": "young_professionals",
    "audience_id": None,
    "occasion": None,
    "offer_text": None,
    "offer_ends_on": None,
    "language": "en",
    "size": "fb",
    "notes": None,
}


@pytest.fixture
def ai(api_app):
    """No AI until the test installs one with its replies; the provider it gets back keeps the prompts."""

    def install(*replies):
        provider = ScriptedProvider([r if isinstance(r, Exception) else json.dumps(r) for r in replies])
        use(AiRouter({AiTask.BRIEF: [provider]}, {}))
        return provider

    def use(router):
        api_app.state.resources = replace(api_app.state.resources, ai_router=router)

    use(AiRouter({}, {}))
    return install


def _brief(seller, **values):
    return seller.client.post(BRIEFS, json={"product_id": seller.product["id"], "goal": "sell_now", **values})


def _values(body, like):
    return {name: body[name] for name in like}


# --- audiences ------------------------------------------------------------------------------------------------------


def test_an_audience_is_saved_changed_and_read_back(user_a):
    client = user_a.client
    made = client.post(AUDIENCES, json=MOTHERS)
    path = f"{AUDIENCES}/{made.json()['id']}"
    changed = client.patch(path, json={"age_max": 45, "interests": [], "spending": None})

    expected = {**MOTHERS, "age_max": 45, "interests": [], "spending": None}
    assert made.status_code == 201, made.text
    assert _values(made.json(), MOTHERS) == MOTHERS
    assert changed.status_code == 200, changed.text
    assert _values(client.get(path).json(), MOTHERS) == expected
    assert client.get(AUDIENCES).json()["items"] == [changed.json()]


def test_refused_audiences(user_a):
    client = user_a.client
    first = client.post(AUDIENCES, json=MOTHERS).json()["id"]
    second = client.post(AUDIENCES, json={"name": "Students"}).json()["id"]

    assert client.post(AUDIENCES, json={"name": "MOTHERS IN DHAKA"}).status_code == 409
    assert client.patch(f"{AUDIENCES}/{second}", json={"name": "mothers in dhaka"}).status_code == 409
    assert client.patch(f"{AUDIENCES}/{first}", json={"name": "MOTHERS in Dhaka"}).status_code == 200
    assert client.patch(f"{AUDIENCES}/{first}", json={"age_min": 50}).status_code == 422  # above the saved age_max
    for rude in ({"name": RUDE}, {"interests": [RUDE]}):
        answer = client.patch(f"{AUDIENCES}/{first}", json=rude)
        assert (answer.status_code, answer.json()["error"]["code"]) == (422, "inappropriate_text")


def test_an_archived_audience_is_hidden_closed_and_comes_back(user_a):
    client = user_a.client
    path = f"{AUDIENCES}/{client.post(AUDIENCES, json=MOTHERS).json()['id']}"

    assert client.post(f"{path}/archive").json()["is_archived"] is True
    assert client.get(AUDIENCES).json()["items"] == []
    assert len(client.get(AUDIENCES, params={"include_archived": True}).json()["items"]) == 1
    assert client.patch(path, json={"age_max": 50}).status_code == 409
    client.post(AUDIENCES, json=MOTHERS)
    assert client.post(f"{path}/restore").status_code == 409  # the name is taken again
    client.patch(f"{AUDIENCES}/{client.get(AUDIENCES).json()['items'][0]['id']}", json={"name": "Others"})
    assert client.post(f"{path}/restore").json()["is_archived"] is False


# --- briefs ---------------------------------------------------------------------------------------------------------


def test_a_brief_needs_a_product_and_a_goal_and_the_rest_has_defaults(user_a):
    made = _brief(user_a)

    assert made.status_code == 201, made.text
    body = made.json()
    assert _values(body, DEFAULTS) == DEFAULTS
    assert (body["product_id"], body["product_name"], body["goal"]) == (user_a.product["id"], "Mustard Oil", "sell_now")
    assert user_a.client.get(f"{BRIEFS}/{body['id']}").json() == body
    assert user_a.client.get(BRIEFS).json()["items"] == [body]


def test_language_and_size_follow_the_buyers(user_a):
    audience = user_a.client.post(AUDIENCES, json=MOTHERS).json()["id"]

    village = _brief(user_a, segment="town_and_rural").json()
    young = _brief(user_a, segment="urban_gen_z", language="en").json()
    own = _brief(user_a, audience_id=audience).json()

    assert (village["language"], village["size"]) == ("bn", "fb")
    assert (young["language"], young["size"]) == ("en", "ig")
    assert (own["segment"], own["audience_id"], own["language"]) == (None, audience, "bn")


def test_a_change_touches_only_what_was_sent(user_a):
    client = user_a.client
    audience = client.post(AUDIENCES, json=MOTHERS).json()["id"]
    made = _brief(user_a, notes="Show the bottle", occasion="eid", segment="festive_shoppers").json()
    path = f"{BRIEFS}/{made['id']}"

    first = client.patch(path, json={"audience_id": audience})
    second = client.patch(path, json={"segment": "family_shoppers", "notes": None})

    changed = {"updated_at": first.json()["updated_at"], "segment": None, "audience_id": audience}
    assert first.json() == {**made, **changed}  # an own audience takes the place of the segment
    assert (second.json()["segment"], second.json()["audience_id"]) == ("family_shoppers", None)
    assert (second.json()["notes"], second.json()["occasion"]) == (None, "eid")


@pytest.mark.parametrize(
    "values",
    [
        {"goal": "offer"},  # neither an old price nor words for the offer
        {"segment": "festive_shoppers"},  # without a festival
        {"offer_text": RUDE},
        {"notes": RUDE},
    ],
)
def test_a_brief_that_says_too_little_or_too_much_is_refused(user_a, values):
    assert _brief(user_a, **values).status_code == 422
    path = f"{BRIEFS}/{_brief(user_a).json()['id']}"
    assert user_a.client.patch(path, json=values).status_code == 422


def test_an_offer_is_an_old_price_or_words(user_a):
    assert _brief(user_a, goal="offer", offer_text="Buy 2 get 1 free").status_code == 201
    user_a.client.patch(f"/api/v1/products/{user_a.product['id']}", json={"original_price": "320"})
    assert _brief(user_a, goal="offer").status_code == 201


def test_a_product_without_photo_or_price_gets_no_brief(user_a):
    client = user_a.client
    bare = client.post("/api/v1/products", json={"brand_id": user_a.brand["id"], "name": "Soap"}).json()["id"]

    answer = client.post(BRIEFS, json={"product_id": bare, "goal": "sell_now"})

    missing = {issue["code"] for issue in answer.json()["error"]["details"]["issues"]}
    assert (answer.status_code, missing) == (422, {"missing_price", "missing_image"})


def test_archived_things_get_no_new_brief(user_a):
    client = user_a.client
    audience = client.post(AUDIENCES, json=MOTHERS).json()["id"]
    using = _brief(user_a, audience_id=audience).json()
    client.post(f"{AUDIENCES}/{audience}/archive")

    assert _brief(user_a, audience_id=audience).status_code == 409
    assert client.patch(f"{BRIEFS}/{using['id']}", json={"notes": "Bright"}).status_code == 200  # it keeps its audience
    client.post(f"/api/v1/products/{user_a.product['id']}/archive")
    assert _brief(user_a).status_code == 409


def test_a_brief_is_archived_and_restored_with_its_product(user_a):
    client, path = user_a.client, f"{BRIEFS}/{_brief(user_a).json()['id']}"

    assert client.post(f"{path}/archive").json()["is_archived"] is True
    assert client.get(BRIEFS).json()["items"] == []
    assert client.patch(path, json={"notes": "x"}).status_code == 409
    client.post(f"/api/v1/products/{user_a.product['id']}/archive")
    assert client.post(f"{path}/restore").status_code == 409
    client.post(f"/api/v1/products/{user_a.product['id']}/restore")
    assert client.post(f"{path}/restore").json()["is_archived"] is False


def test_somebody_elses_audience_is_not_found(user_a, user_b):
    theirs = user_b.client.post(AUDIENCES, json=MOTHERS).json()["id"]

    assert _brief(user_a, audience_id=theirs).status_code == 404
    assert (
        user_a.client.patch(f"{BRIEFS}/{_brief(user_a).json()['id']}", json={"audience_id": theirs}).status_code == 404
    )


def test_briefs_of_one_product(user_a):
    other = {"brand_id": user_a.brand["id"], "name": "Soap"}
    soap = user_a.client.post("/api/v1/products", json=other).json()["id"]
    made = _brief(user_a).json()

    assert user_a.client.get(BRIEFS, params={"product_id": soap}).json()["items"] == []
    assert user_a.client.get(BRIEFS, params={"product_id": made["product_id"]}).json()["items"] == [made]


# --- a draft from free words ----------------------------------------------------------------------------------------


def test_one_ai_call_fills_the_form_and_stores_nothing(user_a, ai):
    provider = ai({"goal": "offer", "occasion": "eid", "segment": "family_shoppers", "price": "250", "invented": 1})

    answer = user_a.client.post(DRAFT, json={"text": "Eid offer for mustard oil, now 250 taka, for families"})

    body = answer.json()
    assert answer.status_code == 200, answer.text
    assert (body["product_id"], body["goal"], body["segment"]) == (user_a.product["id"], "offer", "family_shoppers")
    assert (body["occasion"], body["price"], body["source"]) == ("eid", "250.00", "scripted")
    assert set(body["inferred_fields"]) == {"product_id", "goal", "segment", "occasion", "price"}
    assert body["questions"] == ["offer_text"]
    assert len(provider.prompts) == 1
    assert user_a.client.get(BRIEFS).json()["items"] == []
    assert user_a.client.get(f"/api/v1/products/{user_a.product['id']}").json()["price"] == "285.00"


def test_a_reply_of_the_wrong_shape_gets_one_repair(user_a, ai):
    provider = ai({"goal": "win"}, {"goal": "launch"})

    body = user_a.client.post(DRAFT, json={"text": "Our oil is here"}).json()

    assert (body["goal"], body["source"], len(provider.prompts)) == ("launch", "scripted", 2)


@pytest.mark.parametrize("replies", [[], [ProviderError("down")]])
def test_without_an_ai_rules_fill_the_form(user_a, ai, replies):
    if replies:
        ai(*replies)

    body = user_a.client.post(DRAFT, json={"text": "Mustard oil is back in stock, 285 taka"}).json()

    assert (body["product_id"], body["goal"], body["price"]) == (user_a.product["id"], "restock", "285.00")
    assert (body["source"], body["questions"]) == ("basic", [])


def test_the_chosen_product_and_an_own_audience_count(user_a, ai):
    audience = user_a.client.post(AUDIENCES, json=MOTHERS).json()["id"]
    text = "Sell it to mothers in Dhaka"

    body = user_a.client.post(DRAFT, json={"text": text, "product_id": user_a.product["id"]}).json()

    assert (body["product_id"], body["audience_id"], body["segment"]) == (user_a.product["id"], audience, None)
    assert "product_id" not in body["inferred_fields"]  # the person chose it


def test_refused_drafts(user_a, user_b, ai):
    client = user_a.client
    strange = {"text": "An ad", "product_id": user_b.product["id"]}

    assert client.post(DRAFT, json={"text": "  "}).status_code == 422
    assert client.post(DRAFT, json={"text": "x" * 1001}).status_code == 422
    assert client.post(DRAFT, json={"text": f"{RUDE} sale"}).json()["error"]["code"] == "inappropriate_text"
    assert client.post(DRAFT, json=strange).status_code == 404
