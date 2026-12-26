"""Test infrastructure: factories, clock, scripted AI, fake DNS, no network, seeded random (UT-INFRA-*; P1-13)."""

import json
import os
import random
import socket
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pytest_socket import SocketConnectBlockedError
from sqlalchemy import func, select

from app.db import models
from app.domain.generation import ProviderError
from tests.support import factories
from tests.support.fakes import DnsTimeoutError, FakeResolver, NxDomainError, ScriptedProvider

ROOT = Path(__file__).resolve().parents[3]
MODELS = [
    models.User, models.UserSession, models.AuditEvent, models.Brand, models.Product, models.Ad,
    models.VerificationRun, models.VerificationFinding, models.StoredFile,
]  # fmt: skip


@pytest.mark.tc("UT-INFRA-001")
def test_there_is_a_factory_for_every_model():
    assert {factory.__model__ for factory in factories.ALL} == set(MODELS)


@pytest.mark.tc("UT-INFRA-001")
@pytest.mark.parametrize("factory", factories.ALL, ids=lambda factory: factory.__model__.__name__)
def test_the_same_seed_builds_the_same_values(factory):
    def build():
        factories.reseed(7)
        row = factory.build()
        return {column.key: getattr(row, column.key) for column in factory.__model__.__table__.columns}

    first, second = build(), build()

    assert first == second


@pytest.mark.tc("REG-037")
@pytest.mark.parametrize("factory", factories.ALL, ids=lambda factory: factory.__model__.__name__)
def test_the_values_do_not_depend_on_the_clock(factory, clock):
    def build():
        factories.reseed(7)
        row = factory.build()
        return {column.key: getattr(row, column.key) for column in factory.__model__.__table__.columns}

    first = build()
    clock.shift(timedelta(days=1, seconds=1))

    assert build() == first


@pytest.mark.tc("UT-INFRA-001")
def test_built_values_fit_the_columns():
    user = factories.UserFactory.build()
    product = factories.ProductFactory.build()

    assert user.role == "user"
    assert user.language in {"en", "bn"}
    assert user.email == user.email.lower()
    assert "@" in user.email
    assert user.created_at.tzinfo is not None
    assert product.price == product.price.quantize(Decimal("0.01"))
    assert product.price > 0
    assert product.currency == "BDT"
    assert product.brand.name


@pytest.mark.tc("UT-INFRA-001")
def test_one_of_each_model_persists_and_passes_the_constraints(db_session, model_factories):
    finding = model_factories.VerificationFindingFactory.create_sync()
    model_factories.UserSessionFactory.create_sync()
    model_factories.AuditEventFactory.create_sync()
    model_factories.StoredFileFactory.create_sync()

    assert model_factories.owner_of(finding.run.version.ad.product.brand).id is not None
    for model in MODELS:
        assert db_session.scalar(select(func.count()).select_from(model)) >= 1, model.__name__


@pytest.mark.tc("UT-INFRA-003")
def test_clock_freezes_and_shifts_time_exactly(clock):
    assert datetime.now(UTC) == datetime(2026, 1, 1, tzinfo=UTC)

    clock.shift(timedelta(days=1))

    assert datetime.now(UTC) == datetime(2026, 1, 2, tzinfo=UTC)
    assert datetime.now(UTC) == datetime(2026, 1, 2, tzinfo=UTC)  # no ticking between reads


@pytest.mark.tc("UT-INFRA-004")
def test_scripted_ai_replies_in_order_and_records_prompts(scripted_ai):
    reply = json.dumps({"headline": "Tea"})
    provider = scripted_ai(reply, ProviderError("quota"))

    assert provider.complete("first prompt") == reply
    with pytest.raises(ProviderError, match="quota"):
        provider.complete("second prompt")
    with pytest.raises(AssertionError, match="no scripted reply left"):
        provider.complete("third prompt")
    assert provider.prompts == ["first prompt", "second prompt", "third prompt"]
    assert isinstance(provider, ScriptedProvider)
    assert provider.name == "scripted"


@pytest.mark.tc("UT-INFRA-006")
def test_fake_dns_answers_as_configured(fake_dns):
    fake_dns.add_mx("shop.example", ["mx1.shop.example"])
    fake_dns.add_a("only-a.example", ["192.0.2.10"])
    fake_dns.add_mx("null-mx.example", ["."])
    fake_dns.add_timeout("slow.example")

    assert fake_dns.mx("shop.example") == ["mx1.shop.example"]
    assert fake_dns.mx("Shop.Example.") == ["mx1.shop.example"]
    assert fake_dns.a("only-a.example") == ["192.0.2.10"]
    assert fake_dns.mx("only-a.example") == []
    assert fake_dns.mx("null-mx.example") == ["."]
    with pytest.raises(NxDomainError):
        fake_dns.mx("nowhere.invalid")
    with pytest.raises(DnsTimeoutError):
        fake_dns.a("slow.example")
    assert fake_dns.queries == [
        ("mx", "shop.example"), ("mx", "shop.example"), ("a", "only-a.example"), ("mx", "only-a.example"),
        ("mx", "null-mx.example"), ("mx", "nowhere.invalid"), ("a", "slow.example"),
    ]  # fmt: skip
    assert isinstance(fake_dns, FakeResolver)


@pytest.mark.tc("UT-INFRA-008")
def test_backend_tests_cannot_reach_the_outside_network():
    with pytest.raises(SocketConnectBlockedError):
        socket.create_connection(("192.0.2.1", 80), timeout=1)


@pytest.mark.tc("UT-INFRA-008")
def test_this_machine_is_still_reachable():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        with socket.create_connection(server.getsockname(), timeout=1):
            pass


@pytest.mark.tc("UT-INFRA-008")
def test_random_is_seeded_the_same_way_in_every_run(tmp_path):
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import random\n\ndef test_probe():\n    print('VALUE', random.random(), random.randint(0, 10**9))\n",
        encoding="utf-8",
    )
    (tmp_path / "conftest.py").write_text("from tests.support.plugin import *  # noqa: F403\n", encoding="utf-8")
    environment = {**os.environ, "PYTHONPATH": str(ROOT / "backend"), "DATABASE_URL": "sqlite://", "APP_ENV": "test"}

    def run():
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", "--rootdir", str(tmp_path),
             str(probe)],
            cwd=tmp_path, env=environment, capture_output=True, text=True, encoding="utf-8", check=False,
        )  # fmt: skip
        assert result.returncode == 0, result.stdout + result.stderr
        return next(line for line in result.stdout.splitlines() if "VALUE" in line)

    first, second = run(), run()

    assert first == second


@pytest.mark.tc("UT-INFRA-008")
def test_each_test_starts_from_the_same_seed():
    at_start = random.getstate()
    random.seed(factories.SEED)
    assert random.getstate() == at_start


@pytest.mark.tc("REG-017", "UT-INFRA-001")
def test_dev_lock_pins_greenlet_for_the_sqlalchemy_factories():
    # A fresh install of the dev lock must be able to import the factories; without greenlet every test fails to load.
    lock = (ROOT / "backend" / "requirements-dev.txt").read_text(encoding="utf-8")

    assert any(line.startswith("greenlet==") for line in lock.splitlines())
