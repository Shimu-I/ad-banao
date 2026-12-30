#!/bin/sh
# Install pg_dump and pg_restore 19 on a GitHub runner (Ubuntu), from PostgreSQL's own package archive. The runner's
# own version is older than our server, and pg_dump refuses a server newer than itself.
set -eu

VERSION=19
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y
sudo apt-get install -y --no-install-recommends "postgresql-client-$VERSION"
echo "/usr/lib/postgresql/$VERSION/bin" >> "$GITHUB_PATH"
"/usr/lib/postgresql/$VERSION/bin/pg_dump" --version
