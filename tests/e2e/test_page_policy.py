"""Every page works under a policy without inline styles (P5-19): nothing a page needs is refused."""

import pytest
from conftest import ADMIN_EMAIL, ADMIN_SECRET, sign_in_browser
from pages import AdminLoginPage, CollectionPage, CreatePage
from pages.base import Page
from selenium.webdriver.support.ui import WebDriverWait
from support.policy import refused_by_policy
from support.stack import PASSWORD

SIGNED_OUT = [
    *["/", "/privacy", "/terms", "/signin", "/signup", "/forgot", "/reset?token=none", "/admin-login"],
    "/no-such-page",
]
SELLER = ["/", "/dashboard", "/brands", "/products", "/briefs", "/create", "/profile"]
ADMIN = [f"/admin{page}" for page in ["", "/users", "/activity", "/analytics", "/notifications", "/reports"]]
LOOKS = [(lang, theme) for lang in ("en", "bn") for theme in ("light", "dark")]

CHOOSE_LOOK = """
localStorage.setItem('adbanao-lang', arguments[0]);
localStorage.setItem('adbanao-theme', arguments[1]);
localStorage.setItem('adbanao-guide-hidden', '1');
"""
# The page is there, its waiting pictures are gone and its fonts are loaded.
SETTLED = """
return document.readyState === 'complete' && document.fonts.status === 'loaded'
  && document.querySelector('#root h1, #root h2') !== null
  && document.querySelector('#root [aria-busy="true"]') === null;
"""
LOOK = "return [document.documentElement.lang, document.documentElement.dataset.theme]"
# Both ways a page could bring its own inline style; the policy must stop them, or this test proves nothing.
FORBIDDEN = """
const block = document.createElement('style');
block.textContent = 'body { outline: 7px solid red }';
document.head.append(block);
document.body.setAttribute('style', 'letter-spacing: 7px');
const style = getComputedStyle(document.body);
return [style.outlineWidth, style.letterSpacing];
"""
UNCONFIRMED = """
const send = window.fetch;
window.fetch = async (...request) => {
  const answer = await send(...request);
  if (!answer.url.endsWith('/users/me')) return answer;
  return Response.json({ ...(await answer.json()), needs_email_verification: true });
};
"""


def _open_in_every_look(driver, base_url: str, paths: list[str]) -> None:
    for lang, theme in LOOKS:
        driver.execute_script(CHOOSE_LOOK, lang, theme)
        for path in paths:
            driver.get(f"{base_url}{path}")
            WebDriverWait(driver, 30).until(lambda d: d.execute_script(SETTLED), f"{path} did not finish loading")
            assert driver.current_url == f"{base_url}{path}"
            assert driver.execute_script(LOOK) == [lang, theme], path
            assert refused_by_policy(driver) == [], f"{path} ({lang}, {theme})"


def test_the_browser_refuses_inline_styles_and_the_test_sees_it(driver, base_url):
    driver.get(f"{base_url}/signin")
    WebDriverWait(driver, 30).until(lambda d: d.execute_script(SETTLED))
    assert refused_by_policy(driver) == []

    outline, spacing = driver.execute_script(FORBIDDEN)

    assert outline != "7px"
    assert spacing != "7px"
    refused = refused_by_policy(driver)
    assert len(refused) == 2
    assert all("style-src" in message for message in refused)


def test_pages_for_everyone(driver, base_url):
    driver.get(f"{base_url}/health")  # the choice of a look belongs to the site, so be there first
    _open_in_every_look(driver, base_url, SIGNED_OUT)


def test_pages_of_a_seller(driver, base_url, seller):
    account, product = seller
    colored = account.patch(f"/brands/{product['brand_id']}", json={"primary_colors": ["#0F766E"]})
    assert colored.status_code == 200, colored.text
    ad = account.post(f"/products/{product['id']}/ads", json={})
    assert ad.status_code == 201, ad.text
    brief = account.post("/briefs", json={"product_id": product["id"], "goal": "awareness"})
    assert brief.status_code == 201, brief.text
    of_the_seller = [f"/ads/{ad.json()['id']}", f"/create?ad={ad.json()['id']}", f"/briefs/{brief.json()['id']}"]

    _open_in_every_look(driver, base_url, [*SELLER, *of_the_seller])

    brands = CollectionPage(driver, base_url).open("brands")
    brands.start_edit(brands.names()[0])  # the form shows the brand's colours
    assert refused_by_policy(driver) == []


def test_the_page_that_asks_for_the_emailed_code(driver, base_url, user):
    # Only an account from before sign-up asked for the code can be unconfirmed, so the server's answer is changed.
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": UNCONFIRMED})
    assert user.get("/users/me").json()["needs_email_verification"] is False

    _open_in_every_look(driver, base_url, ["/verify-email"])


def test_pages_of_an_admin(driver, base_url, stack):
    stack.ensure_account(ADMIN_EMAIL, "E2E Admin")
    member = stack.sign_up()
    AdminLoginPage(driver, base_url).sign_in(ADMIN_EMAIL, PASSWORD, ADMIN_SECRET)

    _open_in_every_look(driver, base_url, [*ADMIN, f"/admin/users/{member.get('/users/me').json()['id']}"])


def test_the_editor_while_dragging_and_typing(driver, base_url, seller):
    account, product = seller
    ad = account.post(f"/products/{product['id']}/ads", json={})
    assert ad.status_code == 201, ad.text
    create = CreatePage(driver, base_url).open(ad.json()["id"])
    before, seen = create.piece_position("price"), create.present("piece-price").rect

    create.type_on_ad("headline", "Pure taste of home")
    create.drag("price", -60, -40)
    create.choose_template(1 if create.chosen_template() != 1 else 2)
    create.wait_saved()

    assert create.piece_position("price") != before
    now = create.present("piece-price").rect
    assert (now["x"], now["y"]) != (seen["x"], seen["y"])  # the style is applied, not only set
    assert refused_by_policy(driver) == []


@pytest.mark.usefixtures("user")
def test_the_window_that_crops_a_photo(driver, base_url, photo):
    page = Page(driver, base_url)
    driver.get(f"{base_url}/profile")
    page.present("photo-pick").send_keys(str(photo))

    frame = page.visible("crop-frame")

    assert frame.size["width"] == frame.size["height"] > 100
    assert refused_by_policy(driver) == []
