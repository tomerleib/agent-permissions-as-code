FROM ghcr.io/anomalyco/opencode:2.6.7@sha256:1f445884d59d1ad1e8d54e8cf52ed10c7223eaf708f5ab651c944deef6cd5cea
USER root
RUN if ! command -v curl >/dev/null; then \
      if command -v apk >/dev/null; then apk add --no-cache curl ca-certificates; \
      else apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*; fi; \
    fi && test -x /usr/bin/curl && test -x /usr/local/bin/opencode \
    && mkdir -p /sandbox && chown 1000:1000 /sandbox
ENV HOME=/sandbox
WORKDIR /sandbox
USER 1000:1000
