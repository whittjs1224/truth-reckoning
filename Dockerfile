# Dockerfile for Truth Reckoning (Django + MariaDB).
#
# Build and run it with Docker Compose, which also starts the MariaDB
# database the app needs:
#     docker compose up --build
# then open http://localhost:8000

# Base image: official slim Python
FROM python:3.13-slim

# No .pyc files; show output immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# mysqlclient (the MariaDB driver) is compiled during pip install, so it
# needs a C compiler, the MariaDB/MySQL client headers and pkg-config
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

# The folder inside the container that holds manage.py
WORKDIR /app

# Install the requirements first, so this layer is reused when only the
# code changes
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy the Django project (the folder containing manage.py)
COPY truth_reckoning/ .

EXPOSE 8000

# Default command; docker-compose.yml runs migrations first
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
