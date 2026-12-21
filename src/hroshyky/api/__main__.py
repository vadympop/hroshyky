"""Run the API with `python -m hroshyky.api`."""

import os

import uvicorn

from hroshyky.api.app import create_app
from hroshyky.core.config import Settings
from hroshyky.core.log import setup_logging


def main() -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        # Loopback unless told otherwise; docker-compose.yml sets 0.0.0.0 inside the container.
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
        log_config=None,
    )


if __name__ == "__main__":
    main()
