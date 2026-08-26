FROM procurement-mind-app:local

LABEL org.opencontainers.image.title="ConstructionPolice" \
      org.opencontainers.image.description="ConstructionPolice development runtime" \
      com.docker.compose.project="construction-police" \
      com.docker.compose.service="backend"

USER root

RUN apt-get update \
    && apt-get install --yes --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir "pytest==8.4.2" \
    && mkdir -p /workspace \
    && chown procurement:procurement /workspace

RUN git config --system --add safe.directory /workspace

WORKDIR /workspace

USER procurement

EXPOSE 8000

# Development-only keepalive. Replace with the final FastAPI command when its entry point is ready.
CMD ["tail", "-f", "/dev/null"]
