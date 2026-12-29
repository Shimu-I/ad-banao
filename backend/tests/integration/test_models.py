from decimal import Decimal

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import models
from app.db.models import (
    Ad,
    AdApproval,
    AdStatus,
    Brand,
    CheckResult,
    Product,
    Severity,
    User,
    VerificationFinding,
    VerificationRun,
)
from app.db.session import Base, make_sessionmaker
from app.domain.check_rules import RULES, RULESET_VERSION
from app.repositories import WorkspaceRepository
from app.services.ad_versions import VersionContent, add_version
from app.services.ads import ad_read
from app.verification.ads import Outcome, overall
from tests.support.plugin import shared_engine

engine = shared_engine()
SessionLocal = make_sessionmaker(engine)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def make_ad(db):
    owner = User(email="o@example.com", password_hash="x", display_name="O")
    db.add(owner)
    db.flush()
    home = WorkspaceRepository(db).own(owner.id).workspace_id
    brand = Brand(workspace_id=home, name="Demo Brand", primary_colors=["#112233"])
    product = Product(workspace_id=home, brand=brand, name="Demo Tea", price=Decimal("1299.00"), currency="BDT")
    ad = Ad(workspace_id=home, product=product)
    db.add_all([brand, product, ad])
    db.flush()
    _add_version(db, ad, "aaa")
    return brand, product, ad


def _add_version(db, ad, content_hash):
    add_version(ad, db.scalar(select(User.id)), VersionContent(None, content_hash, None, None))
    db.commit()


@pytest.mark.tc("IT-DB-010")
def test_ad_defaults_and_relationships(db):
    brand, product, ad = make_ad(db)
    assert ad.status == AdStatus.DRAFT
    assert ad_read(ad).language == "en"
    assert product.brand.name == "Demo Brand"
    assert brand.products == [product]
    assert product.price == Decimal("1299.00")


@pytest.mark.tc("IT-DB-010")
def test_product_with_ads_cannot_be_hard_deleted(db):
    _, product, _ = make_ad(db)
    db.delete(product)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.tc("IT-DB-010")
def test_approval_is_invalidated_when_ad_changes(db):
    _, _, ad = make_ad(db)
    ad.current_version.approval = AdApproval(approved_by=db.scalar(select(User.id)))
    db.commit()
    assert ad.approval_is_valid
    _add_version(db, ad, "bbb")  # ad edited after approval
    assert not ad.approval_is_valid


@pytest.mark.tc("IT-DB-010")
def test_unapproved_ad_has_no_valid_approval(db):
    _, _, ad = make_ad(db)
    assert not ad.approval_is_valid


@pytest.mark.tc("UT-VER-004")
def test_run_with_no_findings_is_cannot_verify(db):
    _, _, ad = make_ad(db)
    assert _run_with(db, ad, []).outcome == CheckResult.CANNOT_VERIFY


def _run_with(db, ad, results):
    outcomes = [
        Outcome("price", result.value, "critical" if result == CheckResult.ISSUE_FOUND else None, f"check {i}")
        for i, result in enumerate(results)
    ]
    findings = [
        VerificationFinding(
            rule_code=RULES[0].code,
            result=CheckResult(one.result),
            severity=Severity(one.severity) if one.severity else None,
            message=one.message,
        )
        for one in outcomes
    ]
    outcome = CheckResult(overall(outcomes))
    run = VerificationRun(
        version=ad.current_version, ruleset_version=RULESET_VERSION, outcome=outcome, findings=findings
    )
    db.add(run)
    db.commit()
    return run


@pytest.mark.tc("UT-VER-004")
def test_overall_result_worst_wins(db):
    _, _, ad = make_ad(db)
    assert _run_with(db, ad, [CheckResult.VERIFIED]).outcome == CheckResult.VERIFIED
    assert _run_with(db, ad, [CheckResult.VERIFIED, CheckResult.CANNOT_VERIFY]).outcome == CheckResult.CANNOT_VERIFY
    assert (
        _run_with(db, ad, [CheckResult.VERIFIED, CheckResult.CANNOT_VERIFY, CheckResult.ISSUE_FOUND]).outcome
        == CheckResult.ISSUE_FOUND
    )


@pytest.mark.tc("IT-DB-010")
def test_deleting_ad_deletes_its_runs_and_findings(db):
    _, _, ad = make_ad(db)
    _run_with(db, ad, [CheckResult.VERIFIED])
    db.delete(ad)
    db.commit()
    assert db.query(VerificationRun).count() == 0
    assert db.query(VerificationFinding).count() == 0


@pytest.mark.tc("IT-DB-010")
def test_all_tables_registered():
    names = set(models.Base.metadata.tables)
    assert {"brands", "products", "ads", "verification_runs", "verification_findings"} <= names
