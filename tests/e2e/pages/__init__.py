"""Page objects for the Selenium tests. Selectors use data-testid only."""

from .ad import AdPage
from .admin import AdminLoginPage, AdminPage
from .collection import CollectionPage
from .create import CreatePage
from .dashboard import DashboardPage
from .home import HomePage
from .password import PasswordResetPage
from .signup import SignUpPage
from .variants import VariantsPage

__all__ = [
    "AdPage",
    "AdminLoginPage",
    "AdminPage",
    "CollectionPage",
    "CreatePage",
    "DashboardPage",
    "HomePage",
    "PasswordResetPage",
    "SignUpPage",
    "VariantsPage",
]
