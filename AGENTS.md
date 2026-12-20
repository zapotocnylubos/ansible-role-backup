# Working on this role

This role is one of a fleet of Ansible roles, `zapotocnylubos/ansible-role-*`, that share these rules. A change
across the fleet starts in the workspace, [`zapotocnylubos/ansible-roles`](https://github.com/zapotocnylubos/ansible-roles),
which keeps this file: edit it there and sync it, never in a role.

Each rule says what a role must do. Where a role does not meet one yet, it is brought up to it in a change of its
own, never in passing inside another change.

## Develop and test

- `bin/setup` (needs [uv](https://docs.astral.sh/uv/)) builds `.venv` with the Python it pins, from
  `requirements-dev.txt` (compiled by uv from `requirements-dev.in`), and installs the collections and roles of
  `requirements.yml` into `.ansible/`.
- Lint: `.venv/bin/yamllint .` and `.venv/bin/ansible-lint` (production profile). Test: `.venv/bin/molecule test`.
- Every Molecule scenario runs its hosts as containers (privileged, with Docker inside where the role needs it), so it
  needs Docker and changes nothing on the machine it runs on beyond its own containers, networks and volumes.
- CI (`.github/workflows/ci.yml`): a lint job and a Molecule job on a pinned Ubuntu runner, actions pinned by commit
  with the version in a comment. `release.yml` publishes a pushed tag.
- Scripts of the role's own live in `bin/`.

## Commits

- Straight to `main`, each one whole: the code, its tests and its docs together.
- One subject line in the Conventional Commits form, `feat:`, `fix:`, `docs:`, `build:` or `test:`, saying what the
  change does. The body, when there is one, says why. Renovate's own commits keep its form.
- No attribution trailer of any kind, such as `Co-Authored-By:` naming an AI or a tool.
- Never a secret, a host's address or a person's contact details.

## Design

- **Made to be used, not only to run.** Every way a person uses what the role makes is designed and works: each page
  and API they open, each link a message carries, each command the README gives, what they do next after an alert or
  a failure, the upgrade and the way back. A link leads to a page that answers with what it promises, at the address
  people use, behind the proxy the README shows.
- **Generic.** In its tasks, defaults and templates a role names another only when it deploys through it
  (`compose_app`). Its tests may use others, and its README's recipes may show any. How roles combine is a recipe and
  an end-to-end test, never a variable or a branch in a role.
- **Few variables,** named after the role with underscores (`sni_router_*`). Each optional one has its default and a
  comment in `defaults/main.yml`; a required one is named in a comment there. All are in `meta/argument_specs.yml`,
  `required: true` for those without a default. Internal values are `_<role>_*` in `vars/main.yml`. Nothing a user
  cannot reasonably want to change is a variable.
- **Refuse before changing.** Asserts check every input first and name the variable in their message. A resource of
  the stack's name that the role did not make is refused, never adopted.
- **Safe to run again.** A second run changes nothing, and check mode neither fails nor changes anything.
- **Versions** of what the role installs or deploys are pinned exactly, each with a Renovate regex manager that
  matches it and says what it is. Images are named without a `docker.io/` prefix. YAML files end in `.yml`, YAML
  templates in `.yml.j2`.
- **Metrics:** a role that runs no container writes them atomically to `/var/lib/monitoring/textfile/<role>-*.prom`,
  with a label of its own, never `job`; a container's metrics port listens on `127.0.0.1`.

### Containers, for a role that runs a Compose stack

- Deployed by `zapotocnylubos.compose_app` (`tasks_from: deploy`): `/srv/<stack>`, with the stack's default network
  named after it.
- Every service: an explicit non-root `user:` (root needs a reason written in the README), `cap_drop: ALL` with only
  what it needs added back, `no-new-privileges`, `read_only` where the image allows it, a memory limit and capped
  logs, and a healthcheck, or, where the image has no tool for one, a check the role makes, said in a comment.
- The user is the image's own non-root user, or `65534` when it has none; services that share files run as one uid.
  On a network of its own a container's non-root process binds any port, ports below 1024 included (Docker sets
  `net.ipv4.ip_unprivileged_port_start=0`), so ports inside stay as they are and need no `NET_BIND_SERVICE`.
- Files a service writes belong to its user, also on a fresh install, whose new volume Docker makes root's. Moving
  existing files to a new owner is done with the service stopped, so nothing it writes meanwhile stays root's.
- Only a service clients reach from anywhere (a proxy, a VPN or tunnel endpoint) publishes on every address; any other
  port names its address, metrics `127.0.0.1`. A port variable set empty publishes nothing, so the service can sit
  behind another proxy.
- A front joins the networks of the stacks behind it, as `external: true`, with its service named `proxy`; a backend
  joins no other stack's network. Another stack's service is named by its container, `<stack>-<service>-1`: a service
  name can resolve to either of two stacks.
- Secrets only as files mounted through Compose `secrets`, never in `environment`.
- Settings read only at start: their hash is a label in the compose file, so Compose recreates exactly the service
  concerned on a change, also on the run after one that failed. `recreate` stays `auto`, so compose_app recreates the
  stack for a rotated secret; or `never` when the labels also cover every secret and file the services mount.
- Settings a service reloads: checked by the service itself before they replace the ones in force, and a reload that a
  run did not finish is done by the next.
- A change that moves state (a volume, a directory, a network) carries it over on upgrade, removes the old only when
  it is the stack's own and unused, and is tested.

## Docs

- README sections in this order: What you get, Requirements, Install, Quick start, Options, Recipes, Development,
  License. A role's own sections go after Options, before or after Recipes; one about upgrades is named Upgrading and
  rolling back, one about metrics What it reports. Every option is in the table; every claim is backed by the code
  and, where it can be, a test.
- What you get names every way a person uses the role, and where something is not theirs to use (a page the role does
  not expose, a link that leads elsewhere), Good to know says what to do instead.
- The README's Development section lists what the tests cover, matching `molecule/default/verify.yml`.
- The install version in the README stays in this shape, which Renovate updates:
  `src: git+https://github.com/zapotocnylubos/ansible-role-<name>.git` followed by `version: vX.Y.Z`.
- `CHANGELOG.md`, newest first, one entry per release headed `## X.Y.Z (YYYY-MM-DD)`, which the release workflow
  reads, saying what an upgrade does to a running host.
- Nothing that goes stale: no plans, no history of decisions, no dates in prose, no version repeated where Renovate
  does not update it.

## Tests

- Molecule's default scenario in `molecule/default/`: a host booted with systemd in a container (the current Debian
  stable, and the other platforms of `meta/main.yml` where it matters), Docker inside when the role needs it, and
  beside it whatever the role talks to. Its containers and networks are named `<name>-test` or `<name>-test-*`,
  after the repository with hyphens.
- The sequence is `destroy, create, prepare, check, converge, idempotence, check, verify, destroy`: check mode on a
  fresh host and on a converged one.
- `verify.yml` tests what the README promises, refusals included, and the upgrade from the last release when state
  moves.
- It tests each way of use as a person meets it: it opens the page, follows the link a message carries and checks
  what it leads to, runs the command. That a service runs, or that a message was sent, does not test its use.
- What repeats (a health check, a timer, a renewal, a rotation) is watched past its interval, so a test sees it keep
  working, not only start.
- A change to how roles combine is also tested end to end, with the roles deployed together on one host.

## Release

1. The change, its CHANGELOG entry and the README's install version, in commits on `main`; the last one's subject is
   `<type>: <change>, and release X.Y.Z` or `docs: release X.Y.Z`.
2. CI green on that exact commit.
3. An independent review of the diff before the tag: by someone who did not write it, or for an agent, a separate
   session or subagent given the diff and these rules but not its author's reasoning. It also walks through each way
   of use the change touches, as a person would, and asks what they do next.
4. An annotated tag `vX.Y.Z` on that commit, pushed; the release workflow publishes it. A fix is a patch, a feature or
   a changed default a minor, a change a user must act on a major, with the steps in the CHANGELOG.
5. In a fleet change, roles release in the order of the workspace's `roles.yml`: a role after those it uses, and moved
   to their new releases before its own is tested.
