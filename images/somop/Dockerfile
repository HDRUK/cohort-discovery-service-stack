FROM python:3.13.17-alpine3.24

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/opt/somop

WORKDIR /opt/somop

COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies']))" > requirements.txt \
    && pip install --no-cache-dir -r requirements.txt \
    && adduser -D -u 10001 somop

COPY somop ./somop

USER 10001

ENTRYPOINT ["python", "-m", "somop.cli"]
