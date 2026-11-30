# The Conversation tab of dl-sub-dub for a phone, in a container (docs/phone.md). Built from the root of the repository
# (the compose files of this folder do it):
#   docker build -f docker/Dockerfile -t dl-sub-dub:local .
#   docker build -f docker/Dockerfile -t dl-sub-dub:local --build-arg VOICE=1 .     with Pocket TTS
# The image: about 0.9 GB (ffmpeg and its libraries for the most part), 2.5 GB with the voice.
# Everything that lasts is in /data, a folder of the host: the settings (/data/config/subtitles/config.json), the kept
# conversations, the voice models. Nothing of the user is in the image: no key, no name, no model.
FROM python:3.13-slim-trixie

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore

# The translated voice, optional: Pocket TTS on the processor, with torch without CUDA (gigabytes less). Before the
# code, so that a new version of the code does not download it again.
ARG VOICE=0
RUN if [ "$VOICE" = "1" ]; then \
      pip install torch --index-url https://download.pytorch.org/whl/cpu \
      && pip install pocket-tts soundfile num2words; \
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
