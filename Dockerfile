# Arma Reforger dedicated server image for Flux.
#
# The ACE team's image (ghcr.io/acemod/arma-reforger) with two things added on top, nothing taken
# away: a settings file on the data volume that the hub's panel edits (flux-settings.json, merged
# over the config the image writes from its environment), and a daily scheduled restart
# (FLUX_RESTART_TIME). Why an image at all: FluxOS caps an app at 20 environment variables per
# component and the marketplace spec plus the passwords already use 19, so settings such as
# visibility, BattlEye, voice, AI limit or the join queue cannot travel as variables. See README.md.
#
# The base. CI builds it pinned to the digest it resolved and records that digest in the
# org.opencontainers.image.base.digest label, which the scheduled check compares against.
ARG BASE_IMAGE=ghcr.io/acemod/arma-reforger:latest
FROM ${BASE_IMAGE}

ARG FLUX_IMAGE_VERSION=dev

# Security updates of the base's own packages (the scheduled CI check looks for Debian-Security ones).
RUN apt-get update -y && \
    apt-get upgrade -y --no-install-recommends && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY scripts/flux_settings.py scripts/flux_schedule.py scripts/flux_steam.py scripts/flux-launch.py scripts/flux-run.py /opt/flux/
RUN chmod 0755 /opt/flux/flux-launch.py /opt/flux/flux-run.py

ENV FLUX_IMAGE_VERSION=${FLUX_IMAGE_VERSION}

# The marketplace spec used to carry these three; as image defaults they cost no environment slot
# (FluxOS allows 20 per component). A spec that still sets them wins, as always.
ENV ARMA_MAX_FPS=60 \
    ARMA_PARAMS=-loadSessionSave \
    PERSISTENCE_AUTO_SAVE_INTERVAL=10 \
    FLUX_RESTART_TIME=

# PID 1 supervises the base image's own launcher (python3 /app/launch.py), so a stop is still the
# launcher's graceful stop and a scheduled restart is the same stop followed by the next start.
ENTRYPOINT []
CMD ["python3", "/opt/flux/flux-run.py"]
