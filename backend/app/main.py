"""The ASGI entry (`uvicorn app.main:app`): the one module that builds an app when it is imported.

Everything else, tests included, builds its own app with `app.factory.create_app`.
"""

from app.core.config import get_settings
from app.factory import create_app

app = create_app(get_settings())
