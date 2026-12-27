FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-cache --no-dev

COPY . .

EXPOSE 8000

CMD ["uv", "run", "python", "-m", "api"]
