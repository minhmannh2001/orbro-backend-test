# Shared runtime image: the simulator publishers use it now, the backend will reuse it later,
# so both sides run the exact same ffmpeg build.
FROM python:3.12-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY simulator/ /app/simulator/
RUN ln -s /app/simulator/camctl /usr/local/bin/camctl
