"""One workspace never sees or changes another's data, on every route and in every repository method (P3-03).

The routes come from the app's own OpenAPI document, so a new route is part of these tests from its first day,
or fails `test_every_route_that_changes_something_is_known` until somebody decides who may use it.
"""

import hashlib
import inspect
import re
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.registry import VERSIONED_ROUTERS
from app.api.v1.deps import get_workspace
from app.cli import openapi_document
from app.core.errors import BadRequestError
from app.db.models import (
    Ad,
    AdVariant,
    Audience,
    Brand,
    Brief,
    DesignSpecRecord,
    Job,
    Notification,
    Product,
    User,
    VerificationRun,
    Workspace,
    WorkspaceMember,
)
from app.domain.workspaces import MAY_CHANGE
from app.repositories import (
    AdRepository,
    AudienceRepository,
    BrandRepository,
    BriefRepository,
    DesignSpecRepository,
    ProductRepository,
    WorkspaceRepository,
)
from app.repositories.base import TenantRepository
from app.services.ad_versions import VersionContent, add_version
from app.services.uow import request_units
from app.services.workspaces import WorkspaceService
from tests.api.conftest import (  # noqa: F401  (fixtures)
    PASSWORD,
    api_app,
    base_url,
    new_client,
    no_ai,
    openapi,
    photo_bytes,
    user_a,
    user_b,
)
from tests.unit.test_cutout_picture import outline

HEADER = "X-Workspace"
ROLES = ("owner", "editor", "viewer")
BODIES = {
    "create_brand": {"json": {"name": "Another brand"}},
    "update_brand": {"json": {"tone_notes": "warm"}},
    "update_product": {"json": {"unit": "1L"}},
    "create_ad": {"json": {}},
    "update_ad": {"json": {"headline": "Changed"}},
    "create_ai_background": {"json": {"mood": "festive"}},
    "rewrite_ad_text": {"json": {"field": "headline"}},
    "add_ad_findings": {"json": {"words": []}},
    "generate_product_copy": {"json": {}},
    "upload_brand_logo": {"files": {"file": ("l.jpg", photo_bytes(), "image/jpeg")}},
    "find_logo_colors": {"files": {"file": ("l.jpg", photo_bytes(), "image/jpeg")}},
    "upload_product_image": {"files": {"file": ("p.jpg", photo_bytes(), "image/jpeg")}},
    "upload_product_cutout": {
        "files": {"file": ("c.png", outline(size=(800, 800)), "image/png")},
        "data": {"photo_sha256": hashlib.sha256(photo_bytes()).hexdigest()},
    },
    "create_audience": {"json": {"name": "Another audience"}},
    "update_audience": {"json": {"interests": ["home"]}},
    "update_brief": {"json": {"notes": "Bright"}},
    "draft_brief": {"json": {"text": "An ad for our oil"}},
    "restore_from_backup": {"files": {"file": ("b.zip", b"no zip", "application/zip")}},
}
# About the person themselves, not about a workspace: any role may use them.
PERSONAL = {
    "sign_in", "sign_in_admin", "sign_out", "sign_up", "resend_sign_up_code", "verify_sign_up", "send_email_code",
    "verify_email_code", "request_password_reset", "reset_password", "update_me", "change_password", "upload_avatar",
    "delete_avatar", "delete_my_account", "mark_all_notifications_read", "mark_notification_read", "create_report",
}  # fmt: skip


def _routes():
    """Every operation of the API as (operation id, method, path)."""
    return [
        (operation["operationId"], method, path)
        for path, item in openapi_document()["paths"].items()
        for method, operation in item.items()
        if path.startswith("/api/v1/")
    ]


def _uses_a_workspace():
    """The operation ids whose route asks for the workspace, wherever in its dependencies."""

    def asks(dependant):
        return dependant.call is get_workspace or any(asks(inner) for inner in dependant.dependencies)

    found = {route.operation_id for router in VERSIONED_ROUTERS for route in router.routes if asks(route.dependant)}
    assert len(found) >= 25  # the search still finds the routes
    return found


@pytest.fixture
def shop(user_a, api_app, db_session):  # noqa: F811
    """User A with one of everything, so that each route has something to find: the ids by path parameter."""
    client, storage = user_a.client, api_app.state.resources.storage
    brand_id, product_id = user_a.brand["id"], user_a.product["id"]
    logo = client.post(f"/api/v1/brands/{brand_id}/logo", **BODIES["upload_brand_logo"])
    assert logo.status_code == 200, logo.text
    cutout = client.post(f"/api/v1/products/{product_id}/cutout", **BODIES["upload_product_cutout"])
    assert cutout.status_code == 200, cutout.text
    ad_id = client.post(f"/api/v1/products/{product_id}/ads", json={}).json()["id"]
    backdrop = photo_bytes(color=(1, 2, 3))
    key = f"backgrounds/{hashlib.sha256(backdrop).hexdigest()}.jpg"
    storage.put(key, backdrop, "image/jpeg")
    ad = db_session.get(Ad, ad_id)
    painted = {**ad.scene, "background": f"ai:{key}"}
    picture = ad.current_version.render
    add_version(ad, user_a.user["id"], VersionContent(painted, "a" * 64, picture, None))
    db_session.commit()
    assert client.post(f"/api/v1/ads/{ad_id}/verify").status_code == 200
    queued = client.patch(f"/api/v1/ads/{ad_id}", json={"tagline": "Pure"}, headers={"Prefer": "respond-async"})
    assert client.post(f"/api/v1/ads/{ad_id}/verify").status_code == 200
    audience_id = client.post("/api/v1/audiences", json={"name": "Mothers"}).json()["id"]
    brief = {"product_id": product_id, "goal": "sell_now", "audience_id": audience_id}
    brief_id = client.post("/api/v1/briefs", json=brief).json()["id"]
    suggested = client.post(f"/api/v1/briefs/{brief_id}/variants")
    assert suggested.status_code == 201, suggested.text
    note = Notification(user_id=user_a.user["id"], title="Hello")
    db_session.add(note)
    db_session.commit()
    return {
        "brand_id": brand_id, "product_id": product_id, "ad_id": ad_id, "job_id": queued.json()["job_id"],
        "notification_id": note.id, "version_no": 1, "audience_id": audience_id, "brief_id": brief_id,
        "design_id": suggested.json()["id"], "number": 1,
    }  # fmt: skip


def _call(client, route, ids, **headers):
    operation, method, path = route
    kwargs = dict(BODIES.get(operation, {}))
    if operation == "create_product":
        kwargs = {"json": {"brand_id": ids["brand_id"], "name": "Another product"}}
    if operation == "create_brief":
        kwargs = {"json": {"product_id": ids["product_id"], "goal": "sell_now"}}
    if operation == "preview_ad":
        kwargs = {"json": {"ad_id": ids["ad_id"]}}
    return client.request(method.upper(), path.format(**ids), headers=headers, **kwargs)


def _content(session):
    """Every value of the business tables, to see whether a refused call left something behind."""
    session.expire_all()
    return {
        model.__name__: session.execute(select(*model.__table__.columns).order_by(model.id)).all()
        for model in (Brand, Product, Ad, Audience, Brief, DesignSpecRecord, AdVariant)
    }


def _workspace_of(session, seller):
    return session.scalar(
        select(Workspace).join(WorkspaceMember).where(WorkspaceMember.user_id == seller.user["id"]).limit(1)
    )


def _join(session, seller, workspace, role):
    session.merge(WorkspaceMember(workspace_id=workspace.id, user_id=seller.user["id"], role=role))
    session.commit()


@pytest.mark.tc("SEC-AUTHZ-001")
def test_every_route_with_an_id_answers_404_for_another_workspace(shop, user_a, user_b, db_session):  # noqa: F811
    routes = [route for route in _routes() if "{" in route[2] and "/admin/" not in route[2]]
    before = _content(db_session)

    strangers = {route[0]: _call(user_b.client, route, shop).status_code for route in routes}

    assert len(routes) >= 23
    assert {name: status for name, status in strangers.items() if status != 404} == {}
    assert _content(db_session) == before
    # The same calls find something for its owner, so the 404 above comes from the workspace and not from the call.
    owners = {route[0]: _call(user_a.client, route, shop).status_code for route in routes}
    assert {name: status for name, status in owners.items() if status in {403, 404, 422}} == {}


@pytest.mark.tc("SEC-AUTHZ-001")
def test_lists_filters_and_new_products_do_not_reach_another_workspace(shop, user_b, db_session):  # noqa: F811
    client = user_b.client
    stolen = client.post("/api/v1/products", json={"brand_id": shop["brand_id"], "name": "Sneaky"})
    lists = {
        path: [item["id"] for item in client.get(path).json()["items"]]
        for path in (
            "/api/v1/brands?include_archived=true",
            "/api/v1/products?include_archived=true",
            f"/api/v1/products?brand_id={shop['brand_id']}",
            "/api/v1/ads",
            f"/api/v1/ads?product_id={shop['product_id']}",
        )
    }

    assert stolen.status_code == 404
    assert list(lists.values()) == [[user_b.brand["id"]], [user_b.product["id"]], [], [], []]


@pytest.mark.tc("SEC-AUTHZ-001")
def test_admin_routes_are_closed_to_everybody_else(shop, user_b):  # noqa: F811
    routes = [route for route in _routes() if "/admin/" in route[2]]
    ids = {**shop, "user_id": user_b.user["id"], "report_id": 1}

    assert len(routes) >= 15
    assert {_call(user_b.client, route, ids).status_code for route in routes} == {403}


@pytest.mark.tc("SEC-AUTHZ-001")
def test_naming_somebody_elses_workspace_is_a_404_on_every_route(shop, user_a, user_b, db_session):  # noqa: F811
    inside = _uses_a_workspace()
    routes = [route for route in _routes() if route[0] in inside]
    foreign = str(_workspace_of(db_session, user_a).public_id)
    own = str(_workspace_of(db_session, user_b).public_id)
    before = _content(db_session)

    for name in (foreign, foreign.upper(), "018f0000-0000-7000-8000-000000000000", "1", "x" * 300):
        answers = {route[0]: _call(user_b.client, route, shop, **{HEADER: name}) for route in routes}
        assert {key: a.status_code for key, a in answers.items() if a.status_code != 404} == {}, name
        assert {a.json()["error"]["message"] for a in answers.values()} == {"Workspace not found"}  # all look the same

    assert _content(db_session) == before
    assert user_b.client.get("/api/v1/brands", headers={HEADER: own}).status_code == 200


@pytest.mark.tc("SEC-AUTHZ-002")
def test_every_route_that_changes_something_is_known():
    inside = _uses_a_workspace()
    changing = {name for name, method, path in _routes() if method != "get" and "/admin/" not in path}

    assert changing - inside == PERSONAL


@pytest.mark.tc("SEC-AUTHZ-002")
@pytest.mark.parametrize("role", ROLES)
def test_only_owners_and_editors_change_a_workspace(shop, user_a, user_b, db_session, role):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, role)
    inside = _uses_a_workspace()
    routes = [route for route in _routes() if route[0] in inside and "job" not in route[0]]  # a job is personal
    headers = {HEADER: str(workspace.public_id)}
    before = _content(db_session)

    reads = {r[0]: _call(user_b.client, r, shop, **headers).status_code for r in routes if r[1] == "get"}
    writes = {r[0]: _call(user_b.client, r, shop, **headers).status_code for r in routes if r[1] != "get"}

    assert {name: status for name, status in reads.items() if status in {403, 404, 422}} == {}
    assert len(writes) >= 17
    if role in MAY_CHANGE:
        assert {name: status for name, status in writes.items() if status in {403, 404, 422}} == {}
        assert _content(db_session) != before
    else:
        assert set(writes.values()) == {403}
        assert _content(db_session) == before


@pytest.mark.tc("SEC-AUTHZ-002")
def test_a_viewer_can_still_delete_their_own_account_and_the_workspace_stays(shop, user_a, user_b, db_session):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, "viewer")

    answer = user_b.client.post("/api/v1/users/me/delete", json={"password": PASSWORD})

    assert answer.status_code == 204
    assert user_a.client.get(f"/api/v1/ads/{shop['ad_id']}").status_code == 200
    assert db_session.scalars(select(Workspace.id)).all() == [workspace.id]
    assert db_session.scalars(select(WorkspaceMember.user_id)).all() == [user_a.user["id"]]


@pytest.mark.tc("SEC-AUTHZ-002")
def test_an_owner_cannot_delete_a_workspace_others_work_in(user_a, user_b, db_session):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, "editor")
    made = user_b.client.post(
        "/api/v1/brands", json={"name": "Made by an editor"}, headers={HEADER: str(workspace.public_id)}
    )

    refused = user_a.client.post("/api/v1/users/me/delete", json={"password": PASSWORD})
    left = user_b.client.post("/api/v1/users/me/delete", json={"password": PASSWORD})
    names = [brand["name"] for brand in user_a.client.get("/api/v1/brands").json()["items"]]
    alone = user_a.client.post("/api/v1/users/me/delete", json={"password": PASSWORD})

    assert (made.status_code, refused.status_code, left.status_code, alone.status_code) == (201, 409, 204, 204)
    assert "Other people work in your workspace" in refused.json()["error"]["message"]
    assert "Made by an editor" in names  # it belongs to the workspace, not to the person who left
    assert db_session.scalar(select(func.count(Brand.id))) == 0
    assert db_session.scalar(select(func.count(Workspace.id))) == 0


@pytest.mark.tc("SEC-AUTHZ-001")
def test_who_belongs_to_several_workspaces_must_name_one(user_a, user_b, db_session):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, "editor")

    unnamed = user_b.client.get("/api/v1/brands")
    named = user_b.client.get("/api/v1/brands", headers={HEADER: str(workspace.public_id)})

    assert (unnamed.status_code, unnamed.json()["error"]["code"]) == (400, "workspace_required")
    assert [brand["id"] for brand in named.json()["items"]] == [user_a.brand["id"]]


@pytest.mark.tc("SEC-AUTHZ-001")
def test_a_queued_job_works_in_the_workspace_it_was_asked_in(user_a, user_b, db_session):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, "editor")
    headers = {HEADER: str(workspace.public_id), "Prefer": "respond-async"}

    accepted = user_b.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}, headers=headers)

    job = db_session.get(Job, accepted.json()["job_id"])
    assert (accepted.status_code, accepted.json()["status"]) == (202, "succeeded")
    assert db_session.get(Ad, job.result["ad_id"]).workspace_id == workspace.id
    assert user_a.client.get(f"/api/v1/ads/{job.result['ad_id']}").status_code == 200


@pytest.mark.tc("SEC-AUTHZ-001")
def test_an_archived_workspace_is_not_found(user_a, user_b, db_session):  # noqa: F811
    workspace = _workspace_of(db_session, user_a)
    _join(db_session, user_b, workspace, "editor")
    workspace.archived_at = workspace.created_at
    db_session.commit()

    named = user_b.client.get("/api/v1/brands", headers={HEADER: str(workspace.public_id)})
    unnamed = user_b.client.get("/api/v1/brands")

    assert named.status_code == 404
    assert [brand["id"] for brand in unnamed.json()["items"]] == [user_b.brand["id"]]


# --- repositories -------------------------------------------------------------------------------------------------


def _asked_for_the_ids_of(ad, audience, design):
    """Arguments that find A's rows, for every method of every tenant repository."""
    product, brand, brief = ad.product, ad.product.brand, design.brief
    long_ago = datetime(2020, 1, 1, tzinfo=UTC)
    page = {"limit": 10}
    return {
        BrandRepository: {
            "get": ((brand.id,), {}),
            "list_page": ((), {**page, "include_archived": True, "after": None}),
            "name_taken": ((brand.name,), {}),
        },
        ProductRepository: {
            "get": ((product.id,), {}),
            "list_page": ((), {**page, "brand_id": brand.id, "include_archived": True, "after": None}),
            "name_taken": ((brand.id, product.name), {}),
            "with_same_photo": ((brand.id, "a" * 64), {"exclude_id": 0}),
        },
        AdRepository: {
            "get": ((ad.id,), {}),
            "latest_run": ((ad.id,), {}),
            "list_page": ((), {**page, "product_id": product.id, "before": None}),
            "version": ((ad.id, 1), {}),
            "versions": ((ad.id,), {**page, "before": None}),
        },
        DesignSpecRepository: {
            "latest_drawn": ((brief.id, long_ago), {}),
            "variant": ((design.id, 1, long_ago), {}),
            "brief_of": ((design.id,), {}),
        },
        AudienceRepository: {
            "get": ((audience.id,), {}),
            "list_page": ((), {**page, "include_archived": True, "after": None}),
            "name_taken": ((audience.name,), {}),
            "names": ((), {}),
        },
        BriefRepository: {
            "get": ((brief.id,), {}),
            "list_page": ((), {**page, "product_id": product.id, "include_archived": True, "after": None}),
            "product_names": ((), {}),
        },
    }


@pytest.mark.tc("IT-REPO-002")
def test_no_repository_method_finds_a_row_of_another_workspace(db_session, model_factories):
    product = model_factories.ProductFactory.create_sync(image_sha256="a" * 64)
    ad = model_factories.AdFactory.create_sync(product=product)
    ad.current_version.runs.append(VerificationRun(ruleset_version=1, outcome="verified"))
    ages = {"age_min": 18, "age_max": 65, "gender_focus": "any", "reading_level": "simple"}
    audience = AudienceRepository(db_session).add(ad.workspace_id, Audience(name="Mothers", language="bn", **ages))
    db_session.flush()
    wanted = Brief(product=product, goal="sell_now", audience_id=audience.id, language="bn", size="fb")
    brief = BriefRepository(db_session).add(ad.workspace_id, wanted)
    db_session.flush()
    plan = DesignSpecRecord(brief_id=brief.id, source="basic", playbook_version=1, spec={})
    design = DesignSpecRepository(db_session).add(ad.workspace_id, plan)
    db_session.flush()
    shown = {"scene": {}, "content_hash": "a" * 64, "renderer_version": 1, "background_source": "library"}
    picture = model_factories.FileFactory.create_sync(workspace_id=ad.workspace_id)
    db_session.add(
        AdVariant(workspace_id=ad.workspace_id, design_spec_id=design.id, number=1, picture=picture, **shown)
    )
    db_session.commit()
    empty = WorkspaceRepository(db_session).open(model_factories.UserFactory.create_sync())
    calls = _asked_for_the_ids_of(ad, audience, design)

    assert set(TenantRepository.__subclasses__()) == set(calls)
    for repository, methods in calls.items():
        public = {name for name, _ in inspect.getmembers(repository, inspect.isfunction) if name[0] != "_"}
        assert public - {"add"} == set(methods), repository.__name__  # add is the next test
        for name, (args, kwargs) in methods.items():
            method = getattr(repository(db_session), name)
            assert next(iter(inspect.signature(method).parameters)) == "workspace_id"
            assert method(ad.workspace_id, *args, **kwargs), f"{repository.__name__}.{name} finds it at home"
            assert not method(empty.workspace_id, *args, **kwargs), f"{repository.__name__}.{name}"


@pytest.mark.tc("IT-DB-006")
def test_the_database_refuses_a_parent_from_another_workspace(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync()
    other = model_factories.BrandFactory.create_sync()
    rows = [
        (ProductRepository, Product(brand_id=ad.product.brand_id, name="Stolen", currency="BDT")),
        (AdRepository, Ad(product_id=ad.product_id)),
        (
            BriefRepository,
            Brief(product_id=ad.product_id, goal="offer", segment="family_shoppers", language="bn", size="fb"),
        ),
    ]

    def save(repository, row):
        with db_session.begin_nested():
            repository(db_session).add(other.workspace_id, row)
            db_session.flush()

    for repository, row in rows:
        with pytest.raises(IntegrityError, match=re.compile("foreign key", re.IGNORECASE)):
            save(repository, row)


# --- opening a workspace ------------------------------------------------------------------------------------------


@pytest.mark.tc("SEC-AUTHZ-001")
def test_signing_up_opens_one_workspace_with_the_person_as_owner(new_client, db_session):  # noqa: F811
    client = new_client()
    body = {"email": "rina@example.test", "password": PASSWORD, "display_name": "Rina", "business_name": "Rina's"}
    assert client.post("/api/v1/auth/signup", json=body).status_code == 201

    client.get("/api/v1/brands")
    client.get("/api/v1/brands")

    (workspace,) = db_session.scalars(select(Workspace))
    (member,) = db_session.scalars(select(WorkspaceMember))
    assert (workspace.name, workspace.default_locale, workspace.created_by) == ("Rina's", "en", member.user_id)
    assert (member.workspace_id, member.role) == (workspace.id, "owner")


@pytest.mark.tc("SEC-AUTHZ-001")
def test_an_account_without_a_workspace_gets_one_and_keeps_it(db_session, model_factories):
    user = model_factories.UserFactory.create_sync()
    service = WorkspaceService(request_units(db_session))

    first, second = (service.enter(user.id, None, change=True) for _ in range(2))

    assert first == second
    assert db_session.scalars(select(Workspace.id)).all() == [first.workspace_id]


@pytest.mark.tc("SEC-AUTHZ-001")
def test_two_workspaces_and_no_name_is_refused_by_the_service_too(db_session, model_factories):
    user = model_factories.UserFactory.create_sync()
    for _ in range(2):
        WorkspaceRepository(db_session).open(user)

    with pytest.raises(BadRequestError):
        WorkspaceService(request_units(db_session)).enter(user.id, None, change=False)
    assert db_session.scalar(select(func.count(User.id))) == 1
