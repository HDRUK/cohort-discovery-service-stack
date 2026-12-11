FROM python:3.13.17-alpine3.24

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /opt/somop

COPY pyproject.toml README.md ./
COPY somop ./somop
RUN pip install --no-cache-dir . \
    && adduser -D -u 10001 somop

USER 10001

ENTRYPOINT ["somop"]
