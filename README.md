# Ansible role: backup

[![CI](https://github.com/zapotocnylubos/ansible-role-backup/actions/workflows/ci.yml/badge.svg)](https://github.com/zapotocnylubos/ansible-role-backup/actions/workflows/ci.yml)

Backups that a server which has been taken over cannot read, change or delete, with every run reported to the
monitoring and every backup proven restorable. From one server to a fleet.

- **Client** on every server: a job tars its files (and what its own command dumps), compresses them with zstd,
  encrypts them with [age](https://age-encryption.org) to public keys and streams them over SSH to the store.
- **Store** on one host: plain OpenSSH and one small receiver script. A client can add backups and nothing else.
  It keeps them for a set time, enforces quotas and copies them off-site.
- **Verifier**: holds the private key, restores each job's newest backup every day and runs the project's own
  restore check on it.

## What you get

- **A server cannot read its own backups**: it holds only public keys. Restoring needs the private key, which is
  kept offline and on the verifier.
- **A server cannot delete or replace its backups**: its SSH key may only run the receiver, which offers "add" and
  nothing else. The store names each backup by its own clock, so a server cannot make one look newer than it is.
- **Restores are proven**: every day the verifier decrypts every byte of each job's newest backup and runs the
  project's restore check on the restored files. Retention never removes a job's newest verified backup, so a flood
  of junk cannot push out the last good one.
- **Nothing is silent**: each job's runs, each backup's arrival at the store and each restore check report in the
  metrics of [`zapotocnylubos.monitoring`](https://github.com/zapotocnylubos/ansible-role-monitoring), whose
  BackupFailed and BackupMissed alerts cover all three with no setup.
- **Plain files**: a backup is a `.tar.zst.age` file. With the private key, three standard tools restore it, no
  role, store or database needed.
- One secret in Vault derives every SSH key; no key is made or copied by hand. Release binaries pinned by checksum,
  tested together in CI on every change; safe to run again.

## Requirements

- Debian 12 or 13, or Ubuntu 24.04, on every host. No Docker.
- The store reachable from every client and the verifier on SSH, over a VPN or an allowed address.
- age keys, made once with `age-keygen -pq` from [age 1.3 or newer](https://github.com/FiloSottile/age/releases):
  one kept offline, for disasters, and one for the verifier. `-pq` makes post-quantum keys (`age1pq1...`), which
  backups kept for months want against decryption later; without it `age-keygen` makes classic X25519 keys
  (`age1...`), which the role takes too, but not mixed with post-quantum ones. Distributions may ship an age older
  than 1.3, which has no `-pq`.

## Install

```yaml
# requirements.yml
roles:
  - name: zapotocnylubos.backup
    src: git+https://github.com/zapotocnylubos/ansible-role-backup.git
    version: v1.0.5
```

The role needs no collection.

## Quick start

Set the variables **in inventory** (`group_vars`, `host_vars`), not as role parameters: the store and the verifier
read every client's jobs through `hostvars`, so applying with `--limit` still knows the whole fleet.

```yaml
# group_vars/all.yml: every server backs up
backup_client: true
backup_secret: "{{ vault_backup_secret }}"   # openssl rand -hex 32
backup_age_recipients:
  - age1pq1...   # the offline key: age-keygen -pq -o offline.key, then keep the file off every server
  - age1pq1...   # the verifier's key
```

```yaml
# host_vars/backup.yml: one host is the store, and here the verifier too
backup_store: true
backup_verifier: true
backup_age_identity: "{{ vault_backup_verifier_key }}"   # the key file age-keygen wrote
backup_quota: 50000000000                                 # 50 GB per server, so none can fill the store
backup_offsite:
  type: b2
  account: "{{ vault_b2_key_id }}"
  key: "{{ vault_b2_key }}"
  path: my-backups
```

```yaml
# host_vars/shop.yml: what this server backs up
backup_jobs:
  - name: uploads
    paths: [/srv/shop/uploads]
  - name: db
    command: docker exec shop-db pg_dump -U shop shop > "$BACKUP_DIR/shop.sql"
    restore_check: files/restore-checks/shop-db.sh
```

```yaml
# playbook.yml
- name: Backups
  hosts: all
  become: true
  roles:
    - zapotocnylubos.backup
```

A new or changed job runs once right away, so a job that cannot work is reported within minutes, not tonight. Apply
the store and the verifier too when you add a server or a job: they learn the fleet from the inventory.

**Where the verifier runs.** The verifier holds the private key, so the host it runs on can read every backup.
Running it on the store is the simple setup. To keep the store itself unable to read anything, run the verifier on
another host (`backup_verifier: true` there, with the same `backup_age_identity`).

## Options

Each is in [`defaults/main.yml`](defaults/main.yml) with a comment, and in
[`meta/argument_specs.yml`](meta/argument_specs.yml). Set them in inventory (see [Quick start](#quick-start)).

| Variable                       | Default        | What it does                                                           |
| ------------------------------ | -------------- | ---------------------------------------------------------------------- |
| `backup_client`                | `false`        | Run backup jobs on this host.                                          |
| `backup_store`                 | `false`        | Run the store on this host (one in the inventory).                     |
| `backup_verifier`              | `false`        | Run the restore checks on this host.                                   |
| `backup_secret`                | required       | The fleet's secret, from which every SSH key is derived. In Vault.     |
| `backup_host_label`            | inventory name | The name a client's backups are stored under. Unique in the fleet.     |
| `backup_store_host`            | store's host   | Where the store is reached, when not by its inventory address.         |
| `backup_store_port`            | `22`           | The store's SSH port.                                                  |
| `backup_clients_group`         | `all`          | The group whose hosts with `backup_client` are the store's clients.    |
| `backup_age_recipients`        | required       | The public keys backups are encrypted to.                              |
| `backup_jobs`                  | `[]`           | The jobs; see [Jobs](#jobs).                                           |
| `backup_schedule`              | `daily`        | When a job runs unless it sets `schedule`, as a systemd OnCalendar.    |
| `backup_client_key`            | `""`           | One host's own SSH key instead of the derived one. In Vault.           |
| `backup_store_dir`             | `/srv/backup`  | Where the store keeps the backups.                                     |
| `backup_retention_days`        | `30`           | How long backups are kept.                                             |
| `backup_keep_last`             | `3`            | A job's newest backups that are always kept.                           |
| `backup_quota`                 | `0`            | The most bytes a client may store, 0 for no limit; per host to differ. |
| `backup_offsite`               | `{}`           | An rclone remote every backup is copied to.                            |
| `backup_offsite_schedule`      | `hourly`       | When the off-site copy runs.                                           |
| `backup_age_identity`          | required       | The verifier's private key. In Vault.                                  |
| `backup_verify_schedule`       | `daily`        | When the verifier checks the newest backups.                           |
| `backup_restore_check_timeout` | `30min`        | How long a project's restore check may run.                            |
| `backup_age_version`           | pinned         | The age release installed, checked against `vars/main.yml`.            |
| `backup_rclone_version`        | pinned         | The rclone release installed on the store for the off-site copy.       |

## Jobs

| Key             | What it does                                                                               |
| --------------- | ------------------------------------------------------------------------------------------ |
| `name`          | Lowercase letters, digits and dashes; unique on the host.                                  |
| `paths`         | Absolute paths, archived with their names, owners and permissions, staying on one filesystem. |
| `exclude`       | tar patterns to leave out, such as `"*.tmp"`.                                              |
| `command`       | Run first, as root, by bash with `-euo pipefail`; it writes what it dumps into `$BACKUP_DIR`, which lands in the archive under `dump/`. It cannot write `/usr`, `/boot` or `/etc`, and has its own `/tmp`. |
| `restore_check` | A script on the controller (never on the server), run by the verifier on the restored files. |
| `schedule`      | A systemd OnCalendar; `backup_schedule` (daily) if unset. Runs are spread by up to an hour. One that `systemd-analyze calendar` does not take is refused before the role changes anything of the client (on a host that is also the store or the verifier, their tasks run first). |

A job needs `paths`, a `command`, or both. A job fails, and is reported, when its command, tar, zstd, age or the
upload fails; only a run whose every step succeeded is kept. Files that change while tar reads them are kept as
read.

**A restore check** gets the restored files in `$RESTORE_DIR` (also its working directory) and exits 0 when they
are good. The archive is extracted and checked as an unprivileged user, so it cannot restore setuid-root files or
devices, with no network, nothing writable but its own temporary directory and no access to the key, for at most
`backup_restore_check_timeout`:

```sh
#!/bin/sh
set -eu
grep -q 'CREATE TABLE public.orders' "$RESTORE_DIR/dump/shop.sql"
```

Run a job by hand with `systemctl start --wait backup@db`.

## Restoring

On the verifier, as root, `backup-fetch` lists the backups and writes one, decrypted, as a tar stream:

```sh
backup-fetch                                  # every backup: client, job, name, verified, bytes
mkdir -p /tmp/restore
backup-fetch shop db | tar -x -C /tmp/restore # the newest backup of shop's db job
backup-fetch shop db 20261217T020512Z.tar.zst.age | tar -t
```

**When everything else is gone**, a backup file from the store or the off-site copy, the offline key and
[age 1.3 or newer](https://github.com/FiloSottile/age/releases) are enough (the role puts it on the verifier's
PATH):

```sh
mkdir -p /tmp/restore
age -d -i offline.key < 20261217T020512Z.tar.zst.age | zstd -d | tar -x -C /tmp/restore
```

The off-site copy keeps the store's layout, `<client>/<job>/<time>.tar.zst.age`. CI runs both commands.

## Recipes

**Off-site (recommended).** `backup_offsite` is any [rclone](https://rclone.org/overview/) remote, written as
its config keys, plus `path`. It runs `rclone copy`, never a sync: what the store deletes, by retention or by an
attacker, stays off-site. Give it a key that can write and list but not delete, so a compromised store cannot
wipe the copy either, and set the provider's own lifecycle rule to expire old files:

- Backblaze B2: an application key with `listFiles` and `writeFiles` on the bucket, and a lifecycle rule.
- S3: a policy with `s3:PutObject` and `s3:ListBucket` only, with versioning or Object Lock and a lifecycle rule,
  and `no_check_bucket: true` in `backup_offsite` so that rclone does not try to create the bucket.

**Quotas.** `backup_quota` on the store applies to every client; a client's own `backup_quota` overrides it. The
store refuses an upload that would go over, and the run fails and is reported. A client's jobs run one at a time, and
the store takes one upload of a client at a time, so parallel ones cannot share out its quota; an upload that never
finished counts for up to an hour. The store also refuses uploads of jobs the inventory does not list for the client,
and uploads too small to be a backup.

**A large dataset.** Every run is a full archive, so big, slowly changing data may want a weekly `schedule`. The
monitoring role's BackupMissed expects a success every day (`monitoring_backup_max_age`, 26 hours, one value for
every backup), so a weekly job needs it raised there.

**With [`zapotocnylubos.baseline`](https://github.com/zapotocnylubos/ansible-role-baseline)** on the store, let the clients log in as `backup-store`, on the port sshd listens on, from where they
connect:

```yaml
# host_vars/backup.yml
baseline_ssh_users:
  - backup-store
backup_store_port: 22    # baseline_ssh_port
```

The clients' addresses or interface must be in `baseline_ssh_from`.

**Replacing one server's key**, as when it was taken over: give it its own `backup_client_key` (an unencrypted
ed25519 key from `ssh-keygen -t ed25519`, in Vault) and apply it and the store. Changing `backup_secret` replaces
every key. Changing the age keys affects new backups only; keep old identities as long as their backups.

## What it reports

All three parts write to `/var/lib/monitoring/textfile`, which the monitoring role's agent reads. Everything that
can fail reports in its contract, `backup_last_run_success`, `backup_last_run_timestamp_seconds` and
`backup_last_success_timestamp_seconds` with a `backup` label, so BackupFailed and BackupMissed fire for it:

| `backup` label | From | Fails when |
| --- | --- | --- |
| `<job>` | client | a run fails (also reports `backup_last_size_bytes`) |
| `stored/<client>/<job>` | store | no backup of the job has arrived for a day (success time only) |
| `restore/<client>/<job>` | verifier | the newest backup does not restore, or there is none |
| `store-retention`, `offsite` | store | the store's upkeep or the off-site copy fails |

**When an alert fires**, the `backup` label says where to look and what to run again, as root:

| `backup` label | Read, on | Run again, on |
| --- | --- | --- |
| `<job>` | `journalctl -u backup@<job>`, the client | `systemctl start --wait backup@<job>`, the client, once no run is in progress (below) |
| `stored/<client>/<job>` | `journalctl -u backup@<job>`, the client: its run fails, or it is not scheduled (`systemctl list-timers 'backup-*'`) | `systemctl start --wait backup@<job>`, the client, once no run is in progress (below) |
| `restore/<client>/<job>` | `journalctl -u backup-verify`, the verifier: no backup to check, or it does not restore | `systemctl start --wait backup-verify`, the verifier |
| `store-retention` | `journalctl -u backup-store-retention`, the store | `systemctl start --wait backup-store-retention`, the store |
| `offsite` | `journalctl -u backup-offsite`, the store | `systemctl start --wait backup-offsite`, the store |

On a client, `systemctl start --wait` joins a run of the job still in progress instead of starting a new one, so
look first: `systemctl list-units 'backup@*'` shows the runs in progress (`activating`), and
`systemctl status backup@<job>` since when. A client's jobs run one at a time, in no set order, and a run that waits
names in its journal the job that most likely holds it (it can name one that just finished):
`waiting for backup@<job>, another job of this client, to finish`. A run that hangs
keeps the ones behind it waiting, so their alert is BackupMissed rather than BackupFailed: stop it
(`systemctl stop backup@<job>`), and the ones that waited go on and clear their alerts when they succeed; then run the
stopped one again.

A run that succeeds clears its alert. When every `stored/` alert fires at once, the store's metrics have stopped:
`journalctl -u backup-store-metrics` and `systemctl start --wait backup-store-metrics` on the store. A `stored/`
alert while the client's own `<job>` reports success means a report the store did not see: treat the client as
taken over (see [Good to know](#good-to-know)).

The store also reports `backup_store_newest_timestamp_seconds`, `backup_store_bytes` and `backup_store_files` per
`client` and `backup`, and `backup_store_used_bytes` and `backup_store_quota_bytes` per `client`, for dashboards.
`backup_store_used_bytes` counts what the quota counts: the apparent size of everything in the client's directory on
the store, its backups, uploads not yet committed and the directories themselves.
A client's own report says a run succeeded; the store's says the backup arrived, which a compromised client cannot
fake.

## Sizing

The store holds about *size × retention days ÷ days between runs* per job: 10 GB daily for 30 days is 300 GB, and
the same off-site. The verifier downloads each job's newest backup every day. The role suits jobs of up to tens of
gigabytes; larger, slowly changing data wants a weekly schedule. A client's jobs run one at a time, each waiting for
the one before it however long that takes, so together they must fit between their schedules.

## Good to know

- **A run that fails** is reported and tried again at its next schedule. An upload cut off midway is never kept.
- **Backups made after a server is taken over** cannot be trusted: anyone with the public key can make a valid one,
  which passes the verifier. Older ones stay safe for `backup_retention_days`, so notice a takeover within that time.
- **The verifier's key can mark a backup verified** besides reading; it cannot add, change or delete one.
- **Check mode** works on a configured fleet; on a new host it fails until the first real run has installed
  `python3-apt`.
- **A crafted backup** that expands to far more than its stored size (over 1000 times) fails its check instead of
  filling the verifier's disk.
- **The store's SSH** must accept public keys for the `backup-store` user; check `AllowUsers` or `AllowGroups` if you
  set them.
- **The verifier needs the store's data on its disk** briefly for jobs with a restore check: the job's size, in
  `/var/lib/backup-verifier`.
- **Removing a job** from `backup_jobs` removes its timer, settings and metrics, and once the store is applied its
  backups age out after `backup_retention_days`, the newest ones too. The same holds for a removed client.
- **Turning a part off** (`backup_client: false` and so on) leaves what it installed in place; remove its timers by
  hand.
- **A job's dump** is in the clear in `/var/lib/backup/<job>` while it runs, readable by root only, and removed
  when the run ends. Since a client's jobs run one at a time, there is at most one.
- **A job run by hand** (`systemctl start --wait backup@<job>`) waits for any other job of the client that runs:
  `systemctl list-units 'backup@*'` shows it, and `journalctl -u backup@<job>` says which one it waits for.

## Why not restic, borg or kopia

They encrypt with one symmetric key that both writes and reads the repository, so a server that can make backups
can also read every older one, and usually delete them. Duplicity can encrypt to a public key but restores through
chains of increments; tarsnap has write-only keys but is a paid service. This role makes a full archive each run:
simple and robust, at the cost of storage (see [Sizing](#sizing)).

## Keeping it current

The versions of age and rclone are pinned in [`defaults/main.yml`](defaults/main.yml), with their checksums in
[`vars/main.yml`](vars/main.yml). [Renovate](https://docs.renovatebot.com/) (`renovate.json`) proposes each new
release as a pull request; its CI fails until `bin/checksums` has printed the new checksums and they are committed
to the same pull request. Install the Renovate GitHub app on the repository to turn it on.

## Development

```sh
bin/setup                                       # the pinned tools in .venv, and the collections
.venv/bin/yamllint .
.venv/bin/ansible-lint
.venv/bin/molecule test                         # needs Docker: the hosts are privileged containers
.venv/bin/molecule test --scenario-name fleet
```

CI runs the same on every push. Each host is a container booted with systemd, on a network of the scenario's own;
each scenario checks that check mode neither fails nor changes anything on fresh and on converged hosts, and that a
second run changes nothing.

`default` has two Debian 13 hosts: a store that is also the verifier and a client of itself, and a client that
reaches it by its address on the network, with post-quantum keys. It tests that:

- every installed script passes shellcheck;
- good jobs succeed and report in the monitoring role's contract; a command that fails inside a pipe fails its job,
  which stores nothing; a job over its quota is refused and leaves nothing; a failed run keeps the time of the last
  success;
- an off-site backup restores with the offline key and age, zstd and tar alone, the command above, and
  `backup-fetch` returns a job's dump;
- a client's key cannot list, read or mark backups, escape a path, run a command, use sftp or scp or forward a port;
  an upload cut off midway is never kept; the store refuses a job the client does not have and an upload too small
  to be a backup; parallel uploads cannot share out the quota; committing an upload that does not exist fails at
  once; a job's working directory is root's alone;
- two jobs started together run one after the other, the second's journal naming the first, and both are stored;
  stopping a run that hangs lets the one waiting behind it go on; the lock that keeps one run at a time is root's
  alone;
- the verifier restores the good jobs and fails the ones without a backup, without restoring a setuid file as one
  or letting a check that reads stdin swallow the others; a damaged backup fails its check and a passing one is
  marked verified, and the verifier's journal names the one that does not restore; a backup that expands past its
  limit fails its check; a check that finds the wrong content fails;
- retention keeps a job's newest verified backup and its newest few and removes the rest, stale uploads and the
  backups of a job no longer configured; the store reports each client's usage and each job's newest backup;
  the off-site copy keeps what the store deletes; a job named like the store's metrics keeps its own beside them;
- every timer the role writes is enabled, active and has its next run, and a job's timer runs it on its own, again
  and again;
- a job whose schedule `systemd-analyze calendar` does not take is refused, naming it, before anything changes;
- a removed job leaves no timer, settings or metrics.

`fleet` has a store and verifier on Ubuntu 24.04 and clients on Debian 12, Debian 13 and Ubuntu 24.04, with classic
keys. It tests that two jobs of a client started together both succeed, one waiting for the other; that each
client's backups are stored under its own name and hold its own files, and restore on the verifier; that no client
holds an identity; and that a client's key may only add backups.

## License

MIT
