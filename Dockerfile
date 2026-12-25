FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium xvfb x11vnc novnc websockify ca-certificates fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml README.md ./
COPY src ./src
COPY deploy/start.sh /app/start.sh
RUN pip install --no-cache-dir . && chmod +x /app/start.sh
ENV HOST=0.0.0.0
ENV PORT=8000
ENV DISPLAY=:99
ENV BROWSER_CDP_URL=http://127.0.0.1:9222
EXPOSE 8000 6080
VOLUME ["/data"]
CMD ["/app/start.sh"]
