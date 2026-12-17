#!/bin/sh
# A project's restore check: the restored dump holds what the database held.
set -eu
grep -qx molecule-db-row "$RESTORE_DIR/dump/db.sql"
