"""AdService.approve publishes its audit event only after its transaction commits (IT-UOW-002, P2-05)."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import object_session

from app.core.errors import ConflictError
from app.db.models import AdStatus, AuditEvent, VerificationRun
from app.domain import events
from app.domain.events import DomainEvent
from app.services.activity_log import activity_log
from app.services.ads import AdService
from app.services.uow import request_units


def _service(session, publish) -> AdService:
    """Approval reads no files and calls no AI, so storage, providers and settings stay empty."""
    return AdService(request_units(session, publish), storage=None, providers=[], settings=None)


def _checked_ad(model_factories, *, checked: bool = True):
    ad = model_factories.AdFactory.create_sync()
    if checked:
        ad.current_version.runs.append(VerificationRun(ruleset_version=1, outcome="verified"))
        object_session(ad).commit()
    return ad


def _audit_lines(session) -> int:
    return session.scalar(select(func.count(AuditEvent.id)).where(AuditEvent.action == events.AD_APPROVED))


@pytest.mark.tc("IT-UOW-002")
def test_approve_writes_the_audit_event_only_after_the_approval_is_committed(db_session, model_factories):
    ad = _checked_ad(model_factories)
    owner_id = model_factories.owner_of(ad.product.brand).id
    write_audit = activity_log(db_session)
    seen: list[tuple[list[tuple[str, int | None, str]], bool, int]] = []

    def publish(published) -> None:
        # At publish time the approval's transaction is over and no audit line exists yet.
        lines = [(event.name, event.user_id, event.detail) for event in published]
        seen.append((lines, db_session.in_transaction(), _audit_lines(db_session)))
        write_audit(published)

    approved = _service(db_session, publish).approve(owner_id, ad.id)

    assert approved.approved is True
    assert seen == [([(events.AD_APPROVED, owner_id, ad.product.name)], False, 0)]
    assert _audit_lines(db_session) == 1


@pytest.mark.tc("IT-UOW-002")
def test_a_failed_commit_publishes_no_event_and_leaves_no_audit_line(db_session, model_factories, monkeypatch):
    ad = _checked_ad(model_factories)
    owner_id = model_factories.owner_of(ad.product.brand).id
    published: list[DomainEvent] = []

    def failing_commit() -> None:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(db_session, "commit", failing_commit)
    with pytest.raises(RuntimeError):
        _service(db_session, published.extend).approve(owner_id, ad.id)
    monkeypatch.undo()

    assert published == []
    assert _audit_lines(db_session) == 0
    db_session.refresh(ad)
    assert ad.status != AdStatus.APPROVED


@pytest.mark.tc("IT-UOW-002")
def test_a_refused_approval_publishes_nothing(db_session, model_factories):
    ad = _checked_ad(model_factories, checked=False)
    published: list[DomainEvent] = []

    with pytest.raises(ConflictError):
        _service(db_session, published.extend).approve(model_factories.owner_of(ad.product.brand).id, ad.id)

    assert published == []
    assert _audit_lines(db_session) == 0
