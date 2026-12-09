"""Run the AgentMart API with: uv run python -m api"""

import uvicorn

from core.config import settings


def main() -> None:
    uvicorn.run(
        "api.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
