# The Conversation tab of dl-sub-dub for a phone, in a container (docs/phone.md). Built from the root of the repository
# (the compose files of this folder do it):
#   docker build -f docker/Dockerfile -t dl-sub-dub:local .
#   docker build -f docker/Dockerfile -t dl-sub-dub:local --build-arg VOICE=1 .     with Pocket TTS
# The image: about 0.9 GB (ffmpeg and its libraries for the most part), 2.5 GB with the voice.
# Everything that lasts is in /data, a folder of the host: the settings (/data/config/subtitles/config.json), the kept
# conversations, the voice models. Nothing of the user is in the image: no key, no name, no model.
#
# The base image is named by its version, not by its digest: built on your machine at each update, it takes the security
# fixes of Debian and of Python as they come. A digest would freeze them until someone changes it here.
FROM python:3.13-slim-trixie

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore

# The translated voice, optional: Pocket TTS on the processor, with torch without CUDA (gigabytes less). Before the
# code, so that a new version of the code does not download it again. The versions are the ones of the installer
# (subtitles/models.toml, [environment] and the brick pocket-tts): changed there and here together
# (tests/test_hardening.py holds them to it). What these bring with them comes at the versions the installer was tried
# with (models-constraints.txt): without it, Pocket TTS did not start the day one of its libraries changed.
ARG VOICE=0
COPY subtitles/models-constraints.txt /tmp/models-constraints.txt
RUN if [ "$VOICE" = "1" ]; then \
      pip install -c /tmp/models-constraints.txt torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
      && pip install -c /tmp/models-constraints.txt pocket-tts==4.0.1 soundfile==0.14.0 num2words==0.5.14; \
    fi

WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY subtitles/ subtitles/
RUN pip install ".[claude]" && rm -rf /src

# Run as the account of the host that owns /data (« user » of the compose file), whatever its number: its home, its
# settings and the models of Hugging Face are all in /data.
ENV HOME=/data XDG_CONFIG_HOME=/data/config HF_HOME=/data/huggingface
WORKDIR /data
USER 1000:1000
EXPOSE 4420

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4420/api/health')" || exit 1
CMD ["python", "-m", "subtitles.web"]
