"""What one app holds for its whole life: settings, database engine and sessions, file storage and AI providers.

The app factory builds these once per app and keeps them on `app.state`; request dependencies read them from there.
Building them opens no connection: the engine connects on first use.
"""

from dataclasses import dataclass, field
from threading import BoundedSemaphore

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.router import AiRouter, AiTask
from app.ai.schemas import CopyReply
from app.ai.setup import router_from_settings
from app.core.config import Settings
from app.db.session import make_engine, make_sessionmaker
from app.domain.generation import Provider
from app.services.provider_calls import ProviderCalls
from app.storage import Storage, build_storage


@dataclass(frozen=True)
class AppResources:
    """What one app holds for its whole life: settings, database, file storage and AI providers.

    `ai_router` counts the AI calls of the day in the database and remembers failures; `providers` are its text
    providers for ad words.
    `drawing_turn` lets one request at a time draw an ad, so quick edits cannot pile up and use up a small server's
    memory. The job worker draws one ad at a time by itself.
    """

    settings: Settings
    engine: Engine
    sessionmaker: sessionmaker[Session]
    storage: Storage
    providers: list[Provider]
    ai_router: AiRouter
    drawing_turn: BoundedSemaphore = field(default_factory=BoundedSemaphore)


def build_resources(settings: Settings, engine: Engine | None = None) -> AppResources:
    """Build the resources for settings; pass engine to share one database between several apps (tests)."""
    engine = engine if engine is not None else make_engine(settings.database.url)
    session_factory = make_sessionmaker(engine)
    ai_router = router_from_settings(settings, ProviderCalls(session_factory))
    return AppResources(
        settings=settings,
        engine=engine,
        sessionmaker=session_factory,
        storage=build_storage(settings, session_factory),
        providers=ai_router.writers(AiTask.COPY, CopyReply),
        ai_router=ai_router,
    )
