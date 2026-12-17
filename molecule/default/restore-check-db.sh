#!/bin/sh
# A project's restore check: the restored dump holds what the database held. It also reads stdin, as a careless
# check might, and checks that a setuid-root file in the backup was not restored as one.
set -eu
cat >/dev/null
grep -qx molecule-db-row "$RESTORE_DIR/dump/db.sql"
test -f "$RESTORE_DIR/dump/suid"
test ! -u "$RESTORE_DIR/dump/suid"
test "$(stat -c %u "$RESTORE_DIR/dump/suid")" != 0
