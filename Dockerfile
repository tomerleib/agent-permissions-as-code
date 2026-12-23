FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /sandbox && chown 1000:1000 /sandbox
WORKDIR /sandbox
USER 1000:1000
