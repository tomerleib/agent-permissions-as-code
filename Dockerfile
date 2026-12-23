FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /sandbox && chown 1000:1000 /sandbox
COPY --chmod=0755 scripts/sandbox-fetch.sh /usr/local/bin/apac-fetch
WORKDIR /sandbox
USER 1000:1000
