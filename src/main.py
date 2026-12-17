import logging

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.main import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()

    logger.info(
        msg="Analytics: logging configured",
        extra={
            "log_type": LogType.DEV,
        },
    )


if __name__ == "__main__":
    main()
