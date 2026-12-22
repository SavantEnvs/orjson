# syntax=docker/dockerfile:1.7
#
# Commit image for orjson (https://github.com/ijl/orjson): a Rust (raw CPython C-API) JSON library with a
# Python wrapper. Built ON TOP of the org base image. The Rust toolchain lives at the fixed prefix
# /opt/toolchains/rust (CARGO_HOME/RUSTUP_HOME pinned) and the locked crates are prefetched into
# $CARGO_HOME so mayhem/build.sh can be re-run with no network. The fuzz targets are Atheris harnesses
# run through tiny ELF launchers (build.sh); atheris, maturin and the test deps are pinned into the system
# Python here (root + network), never by build.sh.
#
# Build (from the repo root):
#   DOCKER_BUILDKIT=1 docker build -f mayhem/Dockerfile \
#       --build-arg COMMIT=$(git rev-parse HEAD) \
#       [--build-arg SOURCE_DATE_EPOCH=$(date +%s)] -t orjson-commit:test .

FROM ghcr.io/savantenvs/base:20261023

ARG COMMIT
ARG REPO_URL
# SOURCE_DATE_EPOCH stays an ARG (build.sh unsets it when empty); never baked as ENV.
ARG SOURCE_DATE_EPOCH
# Declared for the build contract; applied to the yyjson C code by mayhem/build.sh.
ARG SANITIZER_FLAGS
ARG MAYHEM_JOBS=

# Cargo.toml: rust-version = "1.95", edition 2024; stable is enough (no nightly feature is enabled).
ARG RUST_CHANNEL=1.95.0

ENV RUSTUP_HOME=/opt/toolchains/rust/rustup \
    CARGO_HOME=/opt/toolchains/rust/cargo \
    PATH=/opt/toolchains/rust/cargo/bin:${PATH}

USER root
RUN apt-get update && apt-get install -yq --no-install-recommends python3-dev \
    && rm -rf /var/lib/apt/lists/*
RUN install -d /opt/toolchains/rust \
 && curl --proto '=https' --tlsv1.2 -fsSL https://sh.rustup.rs -o /tmp/rustup-init.sh \
 && sh /tmp/rustup-init.sh -y --no-modify-path --profile minimal --default-toolchain "${RUST_CHANNEL}" \
 && rm -f /tmp/rustup-init.sh \
 && chown -R 2000:2000 /opt/toolchains/rust
# PEP 668 marks the system interpreter externally-managed, hence --break-system-packages.
RUN pip install --no-cache-dir --break-system-packages atheris==3.1.0 maturin==1.9.6 \
    pytest==9.2.0 pytz==2026.6 python-dateutil==4.0.0 numpy==2.5.5 psutil==7.2.2 pendulum==3.3.0 faker==40.83.0

USER mayhem
WORKDIR /mayhem
COPY --chown=2000:2000 . /mayhem

# Populate the cargo registry (online, this first build only) so build.sh resolves offline later.
RUN cargo fetch --locked
RUN bash mayhem/build.sh
RUN if [ -f mayhem/test.sh ]; then bash mayhem/test.sh; else echo "no mayhem/test.sh — repo ships no functional tests"; fi

LABEL org.opencontainers.image.source="${REPO_URL}" \
      org.opencontainers.image.revision="${COMMIT}" \
      rlenv.tier="commit" \
      rlenv.source_date_epoch="${SOURCE_DATE_EPOCH}" \
      rlenv.user="mayhem"

USER mayhem
WORKDIR /mayhem
