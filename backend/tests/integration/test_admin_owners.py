"""Whose brands, products and ads the admin console counts: the owner of the workspace's, also with several members."""

from datetime import UTC, datetime

import pytest

from app.db.models import WorkspaceMember
from app.domain.admin_stats import Span
from app.repositories.admin_stats import AdminStatsRepository
from app.repositories.admin_users import AdminUserRepository

EVER = Span(datetime(2020, 1, 1, tzinfo=UTC), datetime(2030, 1, 1, tzinfo=UTC))


@pytest.mark.tc("API-ADMIN-001")
def test_what_is_in_a_workspace_counts_once_for_its_first_owner(db_session, model_factories):
    users, stats = AdminUserRepository(db_session), AdminStatsRepository(db_session)
    creators_before = stats.count_creators()  # other tests leave accounts with ads behind
    first = model_factories.UserFactory.create_sync()
    second, editor, other = (model_factories.UserFactory.create_sync() for _ in range(3))
    brand = model_factories.BrandFactory.create_sync(owner=first)
    product = model_factories.ProductFactory.create_sync(brand=brand)
    for _ in range(2):
        model_factories.AdFactory.create_sync(product=product)
    model_factories.AdFactory.create_sync(
        product=model_factories.ProductFactory.create_sync(brand=model_factories.BrandFactory.create_sync(owner=other))
    )
    for person, role in ((second, "owner"), (editor, "editor")):
        db_session.add(WorkspaceMember(workspace_id=brand.workspace_id, user_id=person.id, role=role))
    db_session.commit()

    counts = {}
    for person in (first, second, editor, other):
        row, made = users.find(person.id), users.made_by(person.id, 10)
        assert (made.brand_total, made.product_total, made.ad_total) == (row.brands, row.products, row.ads)
        assert (len(made.brands), len(made.products), len(made.ads)) == (row.brands, row.products, row.ads)
        counts[person.id] = (row.brands, row.products, row.ads)

    assert counts == {first.id: (1, 1, 2), second.id: (0, 0, 0), editor.id: (0, 0, 0), other.id: (1, 1, 1)}
    assert stats.count_creators() == creators_before + 2
    top = stats.top_creators(EVER, creators_before + 2)
    assert [one for one in top if one[0] in counts] == [(first.id, 2), (other.id, 1)]
