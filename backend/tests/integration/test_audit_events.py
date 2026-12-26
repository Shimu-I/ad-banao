"""The audit log and the events of an ad (docs/testing: SEC-LOG-002, IT-UOW-002; P3-10, ADR 0033)."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import activity
from app.db.models import AdEvent, AuditEvent
from app.domain import events
from app.domain.events import AdEventKind, AdMoment, DomainEvent
from app.repositories import AccountDataRepository, WorkspaceRepository
from app.repositories.activity import ActivityRepository, EventFilter


def _lines(session, action):
    return session.scalars(select(AuditEvent).where(AuditEvent.action == action).order_by(AuditEvent.id)).all()


@pytest.mark.tc("API-ADMIN-001")
def test_a_person_is_found_by_what_they_did_and_by_what_was_done_to_them(db_session, model_factories):
    boss, seller, other = (model_factories.UserFactory.create_sync() for _ in range(3))
    for event in (
        DomainEvent(events.LOGIN, seller.id),
        DomainEvent(events.ADMIN_SUSPENDED, seller.id, "spam", actor_id=boss.id),
        DomainEvent(events.ADMIN_ROLE_CHANGED, boss.id, "from server settings"),  # nobody's account did this
        DomainEvent(events.ADMIN_NOTIFIED, None, "everyone: hi", actor_id=boss.id),
        DomainEvent(events.LOGIN, other.id),
    ):
        activity.record(db_session, event)
    db_session.flush()

    def seen(user):
        found = ActivityRepository(db_session).newest(EventFilter(user_id=user.id), limit=10)
        return {(line.action, line.user and line.user.id, line.admin and line.admin.id) for line in found}

    assert seen(seller) == {("login", seller.id, None), ("admin_suspended", seller.id, boss.id)}
    assert seen(boss) == {
        ("admin_suspended", seller.id, boss.id),
        ("admin_role_changed", boss.id, None),
        ("admin_notified", None, boss.id),
    }


@pytest.mark.tc("REG-034")
def test_deleting_an_account_unlinks_its_lines_and_removes_the_events_of_its_ads(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync()
    owner = model_factories.owner_of(ad.product.brand)
    moment = AdMoment(AdEventKind.CREATED, ad.id, ad.current_version_id)
    activity.record(db_session, DomainEvent(events.LOGIN, owner.id))
    activity.record(db_session, DomainEvent(events.AD_CREATED, owner.id, workspace_id=ad.workspace_id, ad=moment))
    db_session.commit()
    ids = db_session.scalars(select(AuditEvent.id).where(AuditEvent.actor_user_id == owner.id)).all()
    ad_id = ad.id

    AccountDataRepository(db_session).erase(owner, WorkspaceRepository(db_session).owned_ids(owner.id))
    db_session.commit()
    db_session.expire_all()

    lines = db_session.scalars(select(AuditEvent).where(AuditEvent.id.in_(ids))).all()
    assert {line.action for line in lines} == {"login", "ad_created"}
    for line in lines:
        assert (line.actor_user_id, line.workspace_id, line.subject_type, line.subject_public_id) == (None,) * 4
    assert db_session.scalars(select(AdEvent).where(AdEvent.ad_id == ad_id)).all() == []


@pytest.mark.tc("IT-DB-003")
@pytest.mark.parametrize("wrong", [{"subject_type": "user"}, {"subject_type": "shop"}])
def test_the_database_refuses_half_a_subject_and_an_unknown_kind(db_session, wrong):
    db_session.add(AuditEvent(action="login", **wrong))
    with pytest.raises((IntegrityError, LookupError)):
        db_session.flush()


@pytest.mark.tc("SEC-LOG-002")
def test_an_event_outside_a_request_has_no_request_id(db_session):
    activity.record(db_session, DomainEvent(events.ACCOUNT_DELETED, None, "an account was deleted"))
    db_session.flush()

    line = _lines(db_session, "account_deleted")[-1]
    assert (line.request_id, line.detail, line.actor_user_id) == (None, "an account was deleted", None)
