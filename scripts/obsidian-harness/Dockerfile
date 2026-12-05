# Runtime for the Obsidian app harness: Node for the driver, Xvfb for a virtual display, and
# the shared libraries Obsidian's Electron needs. Obsidian and its plugins are not in the image:
# they are downloaded, pinned by sha256, into $DATA_DIR and mounted read-only at run time.
FROM node:22-bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        xvfb xauth ca-certificates \
        libgtk-3-0 libnss3 libasound2 libgbm1 libxss1 libxtst6 libsecret-1-0 \
        libnotify4 libdrm2 libxshmfence1 libatspi2.0-0 libcups2 \
        fonts-dejavu-core fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
