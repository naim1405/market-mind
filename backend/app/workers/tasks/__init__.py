import app.db.all_models  # noqa: F401  worker never imports the routers, so register every model here
from app.workers.tasks import facebook  # noqa: F401
