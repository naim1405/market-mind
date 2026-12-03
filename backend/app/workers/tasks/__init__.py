import app.db.all_models  # noqa: F401  worker never imports the routers, so register every model here
from app.workers.tasks import (
    embeddings,  # noqa: F401
    facebook,  # noqa: F401
)
