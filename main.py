"""AgentMart entrypoint.

Runs the FastAPI application defined in api/main.py.
"""

from api.main import app

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
