"""A duplicate the database itself refuses is the same 409 as the code check (API-BRAND-002, prepared in P2-06).

The unique indexes come with P3-04; until then a race between two requests is the only way to reach this path, so
the test makes the commit fail as the database would.
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError
from app.domain.events import DomainEvent
from app.schemas.profiles import BrandCreate, ProductCreate
from app.services.catalogue import BRAND_NAME_TAKEN, PRODUCT_NAME_TAKEN, CatalogueService
from app.services.uow import request_units


def _service(session, published: list[DomainEvent]) -> CatalogueService:
    """Creating a brand or product reads no files and calls no AI, so storage, providers and settings stay empty."""
    return CatalogueService(request_units(session, published.extend), storage=None, providers=[], settings=None)


def _refuse_duplicates(session, monkeypatch) -> None:
    def commit() -> None:
        raise IntegrityError("INSERT ...", {}, Exception("duplicate key value violates unique constraint"))

    monkeypatch.setattr(session, "commit", commit)


@pytest.mark.tc("API-BRAND-002")
def test_a_brand_name_the_database_refuses_is_a_conflict(db_session, model_factories, monkeypatch):
    owner = model_factories.UserFactory.create_sync()
    published: list[DomainEvent] = []
    _refuse_duplicates(db_session, monkeypatch)

    with pytest.raises(ConflictError) as raised:
        _service(db_session, published).create_brand(owner.id, BrandCreate(name="Rongdhonu"))

    assert str(raised.value) == BRAND_NAME_TAKEN
    assert raised.value.status == 409
    assert published == []


@pytest.mark.tc("API-BRAND-002")
def test_a_product_name_the_database_refuses_is_a_conflict(db_session, model_factories, monkeypatch):
    brand = model_factories.BrandFactory.create_sync()
    published: list[DomainEvent] = []
    _refuse_duplicates(db_session, monkeypatch)

    with pytest.raises(ConflictError) as raised:
        _service(db_session, published).create_product(
            model_factories.owner_of(brand).id, ProductCreate(brand_id=brand.id, name="Tea")
        )

    assert str(raised.value) == PRODUCT_NAME_TAKEN
    assert published == []
