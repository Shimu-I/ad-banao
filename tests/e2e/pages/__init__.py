"""Page objects for the Selenium tests. Selectors use data-testid only."""

from .admin import AdminLoginPage, AdminPage
from .create import CreatePage
from .dashboard import DashboardPage
from .home import HomePage
from .password import PasswordResetPage
from .signup import SignUpPage

__all__ = ["AdminLoginPage", "AdminPage", "CreatePage", "DashboardPage", "HomePage", "PasswordResetPage", "SignUpPage"]
