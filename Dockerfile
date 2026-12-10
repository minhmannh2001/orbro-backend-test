# Shared runtime image: the simulator publishers and the backend both use it,
# so both sides run the exact same ffmpeg build.
FROM python:3.12-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY simulator/ /app/simulator/
RUN ln -s /app/simulator/camctl /usr/local/bin/camctl
COPY backend/ /app/backend/
