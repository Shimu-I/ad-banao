"""The planner without a database: what may be chosen, what a reply must keep to, and planning without an AI (P5-10).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-PLAN-001 to 010).
"""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.ai.planner.inputs import BrandVoice, Buyers, PlanInput
from app.ai.planner.options import options_for
from app.ai.planner.plan import make_plan
from app.ai.planner.prompt import plan_prompt
from app.ai.planner.spec import BackgroundSource, DesignSpec
from app.ai.playbook.loader import load_playbook
from app.ai.router import AiRequest, AiRouter, AiTask
from app.ai.schemas import CopyReply
from app.domain.catalog import CopySource, GoalId, Language, OccasionId, ReadingLevel, SegmentId
from app.domain.generation import ProviderError
from app.domain.grounding import Facts, check_generated_text
from app.domain.palette import contrast
from tests.support.fakes import ScriptedProvider

FACTS = Facts(
    name="Mustard Oil",
    price=Decimal(400),
    original_price=Decimal(500),
    currency="BDT",
    unit="1 l",
    key_features=("Wood-pressed", "First press only"),
    allowed_claims=("No added colour",),
    brand_name="Khati Ghani",
    contacts=("01711223344",),
)
BRIEF = PlanInput(
    facts=FACTS, goal=GoalId.OFFER, buyers=Buyers(segment=SegmentId.FAMILY_SHOPPERS), language=Language.BN
)


def _variant(archetype="split_screen", palette="warm_traditional", **changes):
    return {
        "archetype_id": archetype,
        "palette": palette,
        "type_pair": "warm",
        "cta": "Grab the deal",
        "copy_en": {
            "headline": "Oil as it should be",
            "tagline": "Wood-pressed",
            "description": "Mustard oil for home.",
        },
        "copy_bn": {"headline": "খাঁটি সরিষার তেল", "tagline": "কাঠের ঘানির", "description": "ঘরের রান্নার জন্য।"},
        "background": {"source": "library", "tags": ["Kitchen", "warm", "warm"], "prompt": "A warm kitchen"},
        "why": {"layout": "It shows both.", "palette": "Warm.", "fonts": "Soft.", "background": "Calm."},
    } | changes


def _reply(*variants, **changes):
    chosen = variants or (_variant(), _variant("price_focus"), _variant("badge_corner"))
    return json.dumps({"strategy": {"angle": "Taste of home", "message": "Pure oil"}, "variants": chosen} | changes)


def _copy(language="en", **texts):
    return {f"copy_{language}": _variant()[f"copy_{language}"] | texts}


def _plan(replies, wanted=BRIEF):
    provider = ScriptedProvider(replies)
    return *make_plan(AiRouter({AiTask.PLAN: [provider]}, {}), wanted), provider


def _rules(wanted):
    return make_plan(AiRouter({}, {}), wanted)[0]


# --- the choices ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("occasion", [None, *OccasionId])
@pytest.mark.parametrize("goal", list(GoalId))
@pytest.mark.parametrize("segment", list(SegmentId))
def test_every_brief_has_at_least_three_layouts_and_every_one_suits_its_goal(segment, goal, occasion):
    options = options_for(replace(BRIEF, goal=goal, buyers=Buyers(segment=segment), occasion=occasion), load_playbook())

    assert len(options.archetypes) >= 3
    assert all(goal in one.goals for one in options.archetypes)
    assert occasion or "festival_frame" not in [one.id for one in options.archetypes]
    assert options.palettes
    assert options.type_pairs


def test_what_the_brand_decided_is_not_a_choice_any_more():
    brand = BrandVoice(swatches=("#0b6b3a", "#ffffff"), type_pair="soft", traits=("bold",))

    options = options_for(replace(BRIEF, brand=brand), load_playbook())

    assert options.palettes == ("brand",)
    assert [pair.id for pair in options.type_pairs] == ["soft"]
    traits_only = options_for(replace(BRIEF, brand=BrandVoice(traits=("premium",))), load_playbook())
    assert [pair.id for pair in traits_only.type_pairs][:2] == ["light", "soft"]


@pytest.mark.parametrize(
    ("buyers", "segment"),
    [
        (Buyers(), "young_professionals"),
        (Buyers(location="abroad", spending="mid"), "expat_bangladeshis"),
        (Buyers(location="rural", spending="budget"), "town_and_rural"),
        (Buyers(spending="premium", interests=("Jewellery",)), "premium_buyers"),
        (Buyers(age_min=18, age_max=22, interests=("students",)), "urban_gen_z"),
    ],
)
def test_an_own_audience_gets_the_looks_of_the_nearest_group(buyers, segment):
    options = options_for(replace(BRIEF, buyers=buyers), load_playbook())

    assert options.segment.id == segment


def test_an_own_audience_keeps_its_own_reading_level():
    simple = replace(BRIEF, buyers=Buyers(location="abroad", reading_level=ReadingLevel.SIMPLE))

    assert options_for(simple, load_playbook()).reading.headline_words == 6


# --- the question ---------------------------------------------------------------------------------------------------


def test_the_prompt_has_the_facts_and_only_the_fitting_part_of_the_playbook():
    prompt = plan_prompt(BRIEF, options_for(BRIEF, load_playbook()))

    for word in ("Mustard Oil", "Wood-pressed", "split_screen", "price_focus", "Grab the deal", "warm_traditional"):
        assert word in prompt
    for word in ("quiet_space", "luxury_dark", "Follow us", "festival_frame"):
        assert word not in prompt
    banned = load_playbook().copy_rules.banned_claims
    assert all(f'"{claim}"' in prompt for claim in (*banned.en, *banned.bn))


def test_the_prompt_never_has_contacts():
    brand = BrandVoice(vision="Call 01711223344", style="see www.shop.com")
    facts = replace(FACTS, tone_notes="Friendly, mail me@shop.com")
    wanted = replace(BRIEF, facts=facts, notes="Ring +8801711223344", offer_text="Order on www.shop.com", brand=brand)

    prompt = plan_prompt(wanted, options_for(wanted, load_playbook()))

    for contact in ("01711223344", "8801711223344", "www.shop.com", "me@shop.com"):
        assert contact not in prompt


# --- a good reply ---------------------------------------------------------------------------------------------------


def test_a_good_reply_becomes_a_design_with_colours_from_code():
    spec, source, provider = _plan([_reply()])

    assert (source, len(provider.prompts)) == ("scripted", 1)
    assert [variant.archetype_id for variant in spec.variants] == ["split_screen", "price_focus", "badge_corner"]
    first = spec.variants[0]
    assert first.copy_en.headline == "Oil as it should be"
    assert (first.copy_en.cta, first.copy_bn.cta) == ("Grab the deal", "অফারটি নিন")
    assert (first.copy_en.badge, first.copy_bn.badge) == ("20% off", "২০% ছাড়")
    assert first.background.tags == ("kitchen", "warm")
    roles = first.palette_roles
    assert contrast(roles.text, roles.background) >= 4.5
    assert (spec.playbook_version, spec.goal, spec.segment) == (1, "offer", "family_shoppers")
    assert DesignSpec.model_validate_json(spec.model_dump_json()) == spec


def test_the_brands_words_are_in_the_text_and_an_occasion_changes_the_colours():
    brand = BrandVoice(swatches=("#ffffff", "#0b6b3a"), words_always=("Taste of home", "ঘরের স্বাদ", "best oil"))
    plain = replace(BRIEF, brand=brand)
    variants = [_variant(one, "brand") for one in ("split_screen", "price_focus", "badge_corner")]

    spec, _, _ = _plan([_reply(*variants)], plain)
    eid, _, _ = _plan([_reply(*variants)], replace(plain, occasion=OccasionId.EID))

    assert spec.variants[0].copy_en.description == "Mustard oil for home. Taste of home."
    assert spec.variants[0].copy_bn.description == "ঘরের রান্নার জন্য। ঘরের স্বাদ।"
    assert eid.variants[0].palette_roles != spec.variants[0].palette_roles


def test_a_reason_with_an_invented_number_is_replaced_and_the_plan_stays():
    why = _variant()["why"] | {"layout": "It sells 300% more", "fonts": ""}

    spec, source, provider = _plan([_reply(_variant(why=why), _variant("price_focus"), _variant("badge_corner"))])

    assert (source, len(provider.prompts)) == ("scripted", 1)
    reasons = spec.variants[0].rationale
    assert "300" not in reasons.layout
    assert reasons.layout
    assert reasons.fonts
    assert reasons.palette == "Warm."


def test_a_background_nobody_can_use_is_replaced():
    background = {"source": "library", "tags": [], "prompt": "Write www.shop.com on the wall"}

    spec, _, _ = _plan([_reply(_variant(background=background), _variant("price_focus"), _variant("badge_corner"))])

    assert spec.variants[0].background.tags
    assert "www" not in spec.variants[0].background.prompt


# --- a reply that cannot be used ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "problem"),
    [
        (_variant("quiet_space"), "variants.0.archetype_id"),
        (_variant("price_focus"), "different archetype_id"),
        (_variant(palette="luxury_dark"), "variants.0.palette"),
        (_variant(type_pair="comic"), "variants.0.type_pair"),
        (_variant(cta="Buy or cry"), "variants.0.cta"),
        (_variant(**_copy(headline="Only 99 taka")), "variants.0.copy_en.headline: invented_number (99)"),
        (_variant(**_copy(description="The best oil.")), "variants.0.copy_en.description: risky_claim (best)"),
        (_variant(**_copy("bn", headline="সেরা সরিষার তেল")), "variants.0.copy_bn.headline: risky_claim (সেরা)"),
        (_variant(**_copy(headline="one two three four five six seven eight nine")), "9 words, at most 8"),
        (_variant(**_copy(tagline="x" * 91)), "91 characters, at most 90"),
        (_variant(**_copy(tagline="So cheap")), "variants.0.copy_en.tagline: a word the brand never uses"),
        (_variant(**_copy("bn", headline="Pure oil")), "variants.0.copy_bn.headline: not in Bangla"),
        (_variant(background={"source": "camera", "tags": [], "prompt": ""}), "variants.0.background.source"),
    ],
)
def test_a_wrong_reply_is_sent_back_once_with_the_reason(first, problem):
    wanted = replace(BRIEF, brand=BrandVoice(words_never=("cheap",)))
    wrong = _reply(first, _variant("price_focus"), _variant("badge_corner"))

    spec, source, provider = _plan([wrong, _reply()], wanted)

    assert source == "scripted"
    assert problem in provider.prompts[1]
    assert provider.prompts[1].endswith(provider.prompts[0])
    assert spec.variants[0].archetype_id == "split_screen"


def test_two_variants_are_not_enough():
    assert _plan([_reply(_variant(), _variant("price_focus")), _reply()])[1] == "scripted"


def test_after_two_bad_replies_the_next_service_is_asked_and_then_the_rules():
    bad, good = ScriptedProvider(["no JSON", "no JSON"]), ScriptedProvider([_reply()])
    good.name = "second"

    assert make_plan(AiRouter({AiTask.PLAN: [bad, good]}, {}), BRIEF)[1] == "second"
    spec, source, provider = _plan([_reply(_variant("quiet_space")), "no JSON"])
    assert (source, len(provider.prompts), len(spec.variants)) == (CopySource.BASIC, 2, 3)


def test_the_words_of_the_offer_are_facts():
    offer = _variant(**_copy(tagline="Buy 3 get 1 free"))
    reply = _reply(offer, _variant("price_focus"), _variant("badge_corner"))

    assert _plan([reply], replace(BRIEF, offer_text="buy 3 get 1 free"))[1] == "scripted"
    assert _plan([reply, reply])[1] == CopySource.BASIC


# --- without an AI --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("goal", list(GoalId))
@pytest.mark.parametrize("segment", list(SegmentId))
def test_the_rules_plan_three_grounded_variants_the_same_way_each_time(segment, goal):
    wanted = replace(BRIEF, goal=goal, buyers=Buyers(segment=segment), occasion=OccasionId.EID)
    reading = options_for(wanted, load_playbook()).reading

    spec = _rules(wanted)

    assert spec == _rules(wanted)
    assert len({variant.archetype_id for variant in spec.variants}) == 3
    for variant in spec.variants:
        assert variant.background.source != BackgroundSource.GENERATED  # there may be no AI for pictures either
        for copy in (variant.copy_en, variant.copy_bn):
            assert check_generated_text(copy.model_dump(exclude_none=True), FACTS) == []
            assert len(copy.headline.split()) <= reading.headline_words
            assert len(copy.tagline.split()) <= reading.tagline_words


def test_the_rules_keep_to_long_names_and_forbidden_words():
    facts = replace(FACTS, name="Very long name " * 19, key_features=("So cheap", "Wood-pressed"), original_price=None)
    wanted = replace(BRIEF, facts=facts, goal=GoalId.SELL_NOW, brand=BrandVoice(words_never=("cheap", "buy now")))

    spec = _rules(wanted)

    texts = [text for one in spec.variants for text in (one.copy_en.headline, one.copy_en.tagline, one.copy_en.cta)]
    assert max(len(text) for text in texts) <= 60
    assert not [text for text in texts if "cheap" in text.lower() or text == "Buy now"]
    assert "cheap" not in spec.variants[0].copy_en.description


@pytest.mark.parametrize(
    ("changes", "badge"),
    [
        ({"offer_text": "buy 2 get 1 free"}, "20% off"),
        ({"offer_text": "buy 2 get 1 free", "facts": replace(FACTS, original_price=None)}, "buy 2 get 1 free"),
        ({"offer_text": "a free bag with every order", "facts": replace(FACTS, original_price=None)}, None),
        ({"facts": replace(FACTS, original_price=Decimal(401))}, None),
        ({"goal": GoalId.LAUNCH}, "New"),
        ({"goal": GoalId.RESTOCK}, "Back in stock"),
        ({"goal": GoalId.SELL_NOW}, None),
    ],
)
def test_the_badge_comes_from_the_facts(changes, badge):
    assert _rules(replace(BRIEF, **changes)).variants[0].copy_en.badge == badge


def test_reasons_are_in_the_language_of_the_person():
    assert "ব" in _rules(replace(BRIEF, reader_language=Language.BN)).variants[0].rationale.palette
    assert _rules(BRIEF).variants[0].rationale.palette.isascii()


# --- the router -----------------------------------------------------------------------------------------------------


def test_a_check_that_refuses_a_reply_counts_like_a_wrong_shape():
    good = '{"description": "A bag.", "headline": "Bag", "tagline": "Cotton", "cta": "Shop now"}'
    provider, seen = ScriptedProvider([good, good]), []

    def refuse_the_first(reply):
        seen.append(reply.headline)
        if len(seen) == 1:
            raise ProviderError("headline: too dull")

    router = AiRouter({AiTask.COPY: [provider]}, {})
    assert router.run(AiTask.COPY, AiRequest("write"), CopyReply, refuse_the_first).value.headline == "Bag"
    assert "headline: too dull" in provider.prompts[1]


def test_the_last_day_of_an_offer_is_a_fact():
    dated = _variant(**_copy(tagline="Until 15 January"))
    reply = _reply(dated, _variant("price_focus"), _variant("badge_corner"))

    assert _plan([reply], replace(BRIEF, offer_ends_on=date(2027, 1, 15)))[1] == "scripted"


def test_a_dash_between_words_is_not_counted_as_one():
    eight = "Mustard oil – pressed fresh for your whole family"
    first = _variant(**_copy(headline=eight))

    spec, _, provider = _plan([_reply(first, _variant("price_focus"), _variant("badge_corner"))])

    assert spec.variants[0].copy_en.headline == eight
    assert len(provider.prompts) == 1
