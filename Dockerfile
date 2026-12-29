# start from a small Linux computer that already has Python 3.13 and uv
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

# work in this folder inside the container
WORKDIR /app

# install the packages
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# copy in the rest of the project
COPY . .

# start the API
CMD [".venv/bin/fastapi", "run", "src/main.py"]