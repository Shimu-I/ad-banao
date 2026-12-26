"""Brands and products with their details in tables of their own (P3-04): rules of the database, lists, races."""

import threading
from decimal import Decimal

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError
from app.db.models import Brand, BrandColor, KnownCurrency, Product, ProductClaim
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.catalog import Currency
from app.domain.generation import CURRENCY_SYMBOL
from app.repositories import BrandRepository, ProductRepository
from app.schemas.profiles import (
    BrandCreate,
    BrandListQuery,
    BrandUpdate,
    ProductCreate,
    ProductListQuery,
    ProductUpdate,
)
from app.services.catalogue import BRAND_NAME_TAKEN, PRODUCT_NAME_TAKEN, CatalogueService
from app.services.uow import request_units
from tests.integration.test_migrations import db_url  # noqa: F401  (a fixture)
from tests.support import factories


def _service(session):
    return CatalogueService(request_units(session, lambda _: None), storage=None, providers=[], settings=None)


@pytest.fixture
def shop(db_session, model_factories):
    """A product with a price, its brand and the service that changes them."""
    product = model_factories.ProductFactory.create_sync(price=Decimal("100.00"))
    return product, model_factories.owner_of(product.brand).id, _service(db_session)


# --- what the database refuses ------------------------------------------------------------------------------------


@pytest.mark.tc("IT-DB-005")
@pytest.mark.parametrize(
    "statement",
    [
        "update products set price = -1",
        "update products set compare_at_price = price",
        "update products set compare_at_price = price - 1",
        "update products set currency = 'XYZ'",
        "update brand_colors set hex = 'red'",
        "update brand_colors set hex = '#AABBCC'",
        "update brand_colors set hex = '#aabbcg'",
        "update brand_colors set hex = '#aabbc'",
        "update brand_colors set role = 'accent'",
        "insert into brand_traits (brand_id, trait) select id, 'grumpy' from brands",
        "insert into brand_word_rules (brand_id, kind, phrase) select id, 'sometimes', 'fresh' from brands",
    ],
)
def test_the_database_refuses_values_that_make_no_sense(db_session, shop, statement):
    with pytest.raises(IntegrityError):
        db_session.execute(text(statement))


@pytest.mark.tc("IT-DB-005")
def test_the_database_accepts_an_incomplete_price_and_a_real_discount(db_session, shop):
    for statement in (
        "update products set compare_at_price = price + 1",
        "update products set price = null",
        "update products set price = 0",
    ):
        db_session.execute(text(statement))


@pytest.mark.tc("IT-DB-005")
def test_the_currencies_are_the_ones_the_app_knows(db_session):
    stored = {row.code: row.symbol for row in db_session.scalars(select(KnownCurrency))}

    assert stored == {code.value: CURRENCY_SYMBOL[code] for code in Currency}


@pytest.mark.tc("REG-006")
def test_names_are_unique_among_active_rows_whatever_the_case(db_session, model_factories):
    brand = model_factories.BrandFactory.create_sync(name="Rongdhonu", is_archived=True)
    model_factories.BrandFactory.create_sync(owner=model_factories.owner_of(brand), name="rongdhonu")
    model_factories.BrandFactory.create_sync(name="Rongdhonu")  # another person's workspace
    model_factories.ProductFactory.create_sync(brand=brand, name="Tea", is_archived=True)
    model_factories.ProductFactory.create_sync(brand=brand, name="TEA")

    with pytest.raises(IntegrityError):
        model_factories.ProductFactory.create_sync(brand=brand, name="tea")


# --- lists ----------------------------------------------------------------------------------------------------------


@pytest.mark.tc("API-BRAND-001")
def test_colours_keep_their_order_and_role(db_session, model_factories):
    owner = model_factories.UserFactory.create_sync()
    service = _service(db_session)
    made = service.create_brand(
        owner.id, BrandCreate(name="Shonar", primary_colors=["#fff", "#000000"], secondary_colors=["#ffffff"])
    )
    db_session.expire_all()

    assert service.get_brand(owner.id, made.id).primary_colors == ["#FFFFFF", "#000000"]
    changed = service.update_brand(owner.id, made.id, BrandUpdate(primary_colors=["#000000", "#fff", "#abc"]))
    db_session.expire_all()

    assert changed.primary_colors == ["#000000", "#FFFFFF", "#AABBCC"]
    assert service.get_brand(owner.id, made.id) == changed
    assert changed.secondary_colors == ["#FFFFFF"]
    assert service.update_brand(owner.id, made.id, BrandUpdate(primary_colors=[])).primary_colors == []


@pytest.mark.tc("API-PROD-001")
def test_specs_keep_the_kind_of_their_values(db_session, shop):
    product, user_id, service = shop
    specs = {"weight": "500 g", "pieces": 5, "code": "5", "organic": True, "rating": 4.5}
    service.update_product(user_id, product.id, ProductUpdate(specs=specs))
    db_session.expire_all()

    stored = service.get_product(user_id, product.id).specs
    assert {key: (type(value), value) for key, value in stored.items()} == {
        key: (type(value), value) for key, value in specs.items()
    }
    service.update_product(user_id, product.id, ProductUpdate(specs={"organic": 1, "code": "5"}))
    db_session.expire_all()
    assert repr(service.get_product(user_id, product.id).specs) == "{'code': '5', 'organic': 1}"


@pytest.mark.tc("API-PROD-001")
@pytest.mark.parametrize(
    ("claims", "kept"),
    [
        (["A", "B", "C", "D"], ["A", "B", "C"]),
        (["B", "C"], ["B", "C"]),
        (["C", "A"], ["C"]),
        (["New", "A", "B", "C"], []),
        ([], []),
    ],
)
def test_a_claim_that_stays_keeps_who_allowed_it(db_session, shop, claims, kept):
    product, user_id, service = shop
    product.allowed_claims = ["A", "B", "C"]  # nobody's
    db_session.commit()

    answer = service.update_product(user_id, product.id, ProductUpdate(allowed_claims=claims))
    db_session.expire_all()

    assert answer.allowed_claims == service.get_product(user_id, product.id).allowed_claims == claims
    rows = db_session.scalars(select(ProductClaim)).all()
    assert {row.text: row.created_by for row in rows} == {c: None if c in kept else user_id for c in claims}


@pytest.mark.tc("API-PROD-001", "IT-DB-008")
@pytest.mark.parametrize(
    "change", [{"key_features": ["New"]}, {"allowed_claims": ["New"]}, {"specs": {"weight": "1 kg"}}]
)
def test_changing_a_list_changes_the_product_and_repeating_it_does_not(db_session, shop, change):
    product, user_id, service = shop
    before = service.get_product(user_id, product.id).updated_at

    first = service.update_product(user_id, product.id, ProductUpdate(**change)).updated_at
    again = service.update_product(user_id, product.id, ProductUpdate(**change)).updated_at

    assert before < first == again


@pytest.mark.tc("IT-REPO-001")
def test_a_longer_list_needs_no_more_statements(db_session, model_factories):
    owner = model_factories.UserFactory.create_sync()
    service, seen = _service(db_session), []

    def count(*_):
        seen.append(1)

    def statements(read):
        db_session.expunge_all()
        seen.clear()
        assert read().items
        return len(seen)

    def both():
        return (
            statements(lambda: service.list_brands(owner.id, BrandListQuery())),
            statements(lambda: service.list_products(owner.id, ProductListQuery())),
        )

    owner_id = owner.id
    first = model_factories.BrandFactory.create_sync(owner=owner)
    model_factories.ProductFactory.create_sync(brand=first)
    event.listen(db_session.get_bind(), "before_cursor_execute", count)
    try:
        one = both()
        owner = db_session.get_one(type(owner), owner_id)
        for _ in range(3):
            brand = model_factories.BrandFactory.create_sync(owner=owner)
            model_factories.ProductFactory.create_sync(brand=brand)
        assert both() == one
    finally:
        event.remove(db_session.get_bind(), "before_cursor_execute", count)


# --- prices ---------------------------------------------------------------------------------------------------------


@pytest.mark.tc("API-PROD-002")
def test_an_original_price_equal_to_the_price_is_refused(app_client):
    signed_up = app_client.post(
        "/api/v1/auth/signup",
        json={"email": "owner@example.com", "password": "blue-River-42", "display_name": "Owner"},
    )
    assert signed_up.status_code == 201, signed_up.text
    brand = app_client.post("/api/v1/brands", json={"name": "Shonar"}).json()["id"]
    body = {"brand_id": brand, "name": "Oil", "price": "285", "original_price": "285"}

    refused = app_client.post("/api/v1/products", json=body)
    made = app_client.post("/api/v1/products", json=body | {"original_price": "320"}).json()
    raised = app_client.patch(f"/api/v1/products/{made['id']}", json={"price": "320"})

    assert (refused.status_code, raised.status_code) == (422, 422)
    assert "must be higher" in refused.text
    assert "must be higher" in raised.text
    assert app_client.get(f"/api/v1/products/{made['id']}").json()["price"] == "285.00"


# --- two at the same moment -----------------------------------------------------------------------------------------


@pytest.fixture
def sessions(db_url):  # noqa: F811
    """Sessions that really commit, on a PostgreSQL database of their own."""
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    yield make_sessionmaker(engine)
    engine.dispose()


def _at_once(sessions, *calls):
    """Run each call in its own thread and session; the answers, or the conflicts, in the order given."""
    answers = [None] * len(calls)

    def run(place):
        with sessions() as session:
            try:
                answers[place] = calls[place](_service(session))
            except ConflictError as exc:
                answers[place] = str(exc)

    threads = [threading.Thread(target=run, args=(place,)) for place in range(len(calls))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return answers


def _meet_after(monkeypatch, owner, name):
    """Both callers get their answer from this method before either goes on."""
    both, original = threading.Barrier(2, timeout=20), getattr(owner, name)

    def wait(*args, **kwargs):
        answer = original(*args, **kwargs)
        both.wait()
        return answer

    monkeypatch.setattr(owner, name, wait)


def _filled(sessions):
    with sessions() as session:
        factories.bind(session)
        try:
            product = factories.ProductFactory.create_sync(key_features=["A", "B"])
            return factories.owner_of(product.brand).id, product.brand_id, product.id
        finally:
            factories.bind(None)


@pytest.mark.tc("IT-DB-004", "REG-006")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_of_two_brands_with_one_name_at_the_same_moment_one_is_kept(sessions, monkeypatch):
    user_id, _, _ = _filled(sessions)
    _meet_after(monkeypatch, BrandRepository, "name_taken")  # both were told that the name is free

    answers = _at_once(sessions, *[lambda one: one.create_brand(user_id, BrandCreate(name="Rongdhonu")).name] * 2)

    assert sorted(answers) == sorted(["Rongdhonu", BRAND_NAME_TAKEN])
    with sessions() as session:
        assert session.scalar(select(func.count()).where(Brand.name == "Rongdhonu")) == 1


@pytest.mark.tc("IT-DB-004", "REG-006")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_of_two_products_with_one_name_at_the_same_moment_one_is_kept(sessions, monkeypatch):
    user_id, brand_id, _ = _filled(sessions)
    _meet_after(monkeypatch, ProductRepository, "name_taken")

    form = ProductCreate(brand_id=brand_id, name="Mango pickle", allowed_claims=["Homemade"])
    answers = _at_once(sessions, *[lambda one: one.create_product(user_id, form).name] * 2)

    assert sorted(answers) == sorted(["Mango pickle", PRODUCT_NAME_TAKEN])
    with sessions() as session:
        assert session.scalar(select(func.count()).where(Product.name == "Mango pickle")) == 1


@pytest.mark.tc("IT-DB-004")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
@pytest.mark.parametrize("second", [["A", "B", "Y"], ["Y"]])
def test_of_two_changes_of_one_list_the_last_one_stays_whole(sessions, second):
    user_id, _, product_id = _filled(sessions)
    lists = [["A", "B", "X"], second]
    with sessions() as holder:  # keeps both requests waiting until both have asked for the row
        holder.execute(select(Product).where(Product.id == product_id).with_for_update())
        release = threading.Timer(1, holder.rollback)
        release.start()
        answers = _at_once(
            sessions,
            *[
                lambda one, new=new: (
                    one.update_product(user_id, product_id, ProductUpdate(key_features=new)).key_features
                )
                for new in lists
            ],
        )
        release.join()

    with sessions() as session:
        assert session.get_one(Product, product_id).key_features in lists  # never a mixture of the two
    assert all(answer in lists for answer in answers)  # read after the commit: it may show the later change


@pytest.mark.tc("API-BRAND-002")
def test_a_broken_rule_that_is_not_the_name_is_not_called_a_name_conflict(db_session, model_factories):
    brand = model_factories.BrandFactory.create_sync()
    brand.colors.append(BrandColor(role="primary", position=9, hex="red"))

    with pytest.raises(IntegrityError):
        _service(db_session).update_brand(model_factories.owner_of(brand).id, brand.id, BrandUpdate(tone_notes="Warm"))
