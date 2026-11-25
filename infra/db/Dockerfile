# Groundwork database image = the official pgvector image + ParadeDB pg_search (BM25 full-text search in Postgres).
# Why: R3 hybrid search needs real BM25 next to the vectors, in the same database. Postgres' built-in ts_rank has
# no IDF (rare-word weighting), which is what makes keyword search strong on names and ticket IDs.
# Built by `docker compose build` (see docker-compose.yml). Same Postgres 18, so the existing data volume is reused.
FROM pgvector/pgvector:0.8.7-pg18

ARG PG_SEARCH_VERSION=0.27.1

# Download the arm64 package for this image's Debian release, check it against the pinned SHA-256, install it.
# Checksums were computed from the GitHub release files on 2026-11-25.
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl; \
    arch="$(dpkg --print-architecture)"; \
    codename="$(. /etc/os-release && echo "$VERSION_CODENAME")"; \
    case "$arch-$codename" in \
        arm64-trixie)   checksum="e3ba66ac1082f70d6d1b7da3959267a0b08bce5637361e5fc5befc7896484826" ;; \
        arm64-bookworm) checksum="b2dd58368fa3227e9fd7f08cb087a3530e1c8c8831aeb1b48e50703dc7c5c358" ;; \
        *) echo "no pinned pg_search package for $arch-$codename" >&2; exit 1 ;; \
    esac; \
    deb="postgresql-18-pg-search_${PG_SEARCH_VERSION}-1PARADEDB-${codename}_${arch}.deb"; \
    curl -fsSL -o /tmp/pg_search.deb "https://github.com/paradedb/paradedb/releases/download/v${PG_SEARCH_VERSION}/${deb}"; \
    echo "${checksum} */tmp/pg_search.deb" | sha256sum --strict --check -; \
    apt-get install -y --no-install-recommends /tmp/pg_search.deb; \
    apt-get purge -y --auto-remove curl; \
    rm -rf /tmp/pg_search.deb /var/lib/apt/lists/*
