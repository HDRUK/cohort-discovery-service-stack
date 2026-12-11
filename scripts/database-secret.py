#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
import urllib.parse

POSTGRES_SCHEMES = {"postgresql", "postgres"}


def bunny_settings(uri):
    parts = urllib.parse.urlsplit(uri)
    if parts.scheme not in POSTGRES_SCHEMES:
        raise ValueError("the URI must start with postgresql:// or postgres://")
    database = parts.path.lstrip("/")
    missing = [
        name for name, value in (
            ("username", parts.username), ("password", parts.password), ("host", parts.hostname), ("database", database),
        ) if not value
    ]
    if missing:
        raise ValueError(f"the URI has no {', '.join(missing)}")
    schema = urllib.parse.parse_qs(parts.query).get("schema", ["public"])[0]
    return {
        "DATASOURCE_DB_DRIVERNAME": "postgresql",
        "DATASOURCE_DB_HOST": parts.hostname,
        "DATASOURCE_DB_PORT": str(parts.port or 5432),
        "DATASOURCE_DB_DATABASE": urllib.parse.unquote(database),
        "DATASOURCE_DB_USERNAME": urllib.parse.unquote(parts.username),
        "DATASOURCE_DB_PASSWORD": urllib.parse.unquote(parts.password),
        "DATASOURCE_DB_SCHEMA": schema,
    }


def secret_manifest(name, settings):
    return {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name}, "type": "Opaque", "stringData": settings}


def main():
    parser = argparse.ArgumentParser(
        description="Read postgresql://user:password@host:port/database?schema=name on stdin and write it as a "
        "Secret of BUNNY datasource settings, for a provision.json collection's database.secret.",
    )
    parser.add_argument("name", help="the Secret's name, as database.secret in provision.json")
    parser.add_argument("--namespace", default="cohort-discovery", help="the release namespace (default cohort-discovery)")
    parser.add_argument("--context", help="the kubectl context (default the current one)")
    args = parser.parse_args()

    try:
        settings = bunny_settings(sys.stdin.readline().strip())
    except ValueError as error:
        sys.exit(f"database-secret: {error}")
    context = ["--context", args.context] if args.context else []
    subprocess.run(
        ["kubectl", *context, "--namespace", args.namespace, "apply", "-f", "-"],
        input=json.dumps(secret_manifest(args.name, settings)), text=True, check=True,
    )


if __name__ == "__main__":
    main()
