# Changelog

## 1.0.5 (2026-12-21)

- Fix: a job no longer fails because another job of the same client uploads for more than an hour. A client's jobs
  now run one at a time on the client: a job started while another runs waits for it, however long it takes, and its
  journal names the job it waits for. Until now it failed after an hour of waiting on the store.
- A run that hangs keeps the jobs behind it waiting, so they fire BackupMissed instead of BackupFailed after an hour;
  `systemctl stop backup@<job>` on the hung one lets them go on.
- Docs: a client's jobs must fit between their schedules together; what to do when a run hangs; a job run by hand may
  wait behind another.
- The upgrade changes the client's run script only; a run in progress finishes as before. The store and what it
  accepts are unchanged, so clients and the store can be upgraded in any order, and nothing needs doing.

## 1.0.4 (2026-12-20)

- Fix: a job's `schedule` that `systemd-analyze calendar` does not take is refused, naming the job, before the role
  changes anything of the client, instead of failing after its timer is written. On a host that is also the store or
  the verifier, their tasks run first, as before.
- Docs: what to read and what to run again for each alert's `backup` label, and what `backup_store_used_bytes`
  counts.
- Tests: every timer is active with a next run, and a job's timer is seen to run it twice on its own.
- The upgrade changes nothing on a running store or client beyond refusing a schedule systemd does not take.

## 1.0.3 (2026-12-20)

- Docs: post-quantum keys come from `age-keygen -pq`. The README said `age-keygen` made them by default, so keys made
  as it said were classic X25519 ones, which the role takes too but which do not protect against decryption later.

## 1.0.2 (2026-12-18)

- Docs: one wording for the size of a setup, from one server to a fleet.

## 1.0.1 (2026-12-18)

- Docs: a recipe for a store that also runs the baseline role.

## 1.0.0 (2026-12-17)

- A client on every server: jobs of paths and a command's dump, tarred, compressed with zstd, encrypted with age
  to public keys and streamed over SSH, with every run reported in the monitoring role's metrics.
- A store on plain OpenSSH whose clients may only add backups, named by the store's clock, with quotas, retention
  that keeps a job's newest verified backup, and an off-site copy with rclone.
- A verifier that restores each job's newest backup every day and runs the project's restore check in a sandbox.
- One secret derives every SSH key. age v1.4.0 and rclone v1.76.1, pinned by checksum.
- Molecule tests of a store, verifier and client on one host (with check mode on a fresh host), attacks on the
  store, crafted backups, retention against junk, and a fleet of Debian 12 and 13 clients.
