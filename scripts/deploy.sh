#!/usr/bin/env sh
set -eu

test -f .env || cp .env.example .env
docker compose up --build -d
docker compose ps
