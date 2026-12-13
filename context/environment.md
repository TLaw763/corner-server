# Environment (machine facts)

Facts the assistant needs to build, test and run things on each machine. **No secrets.** No passwords, keys, tokens or serial numbers. Note *where* a secret lives (for example "API key is in `.env.local`, copied by the owner"), never its value.

The assistant fills this in during the bootstrap session with read-only version checks, and updates it whenever something changes.

---

## Machine: _hostname_

| Item | Value | Checked |
|---|---|---|
| OS and version | | |
| Git / GitHub CLI + signed-in account | _account name only_ | |
| Language runtime(s) + version | _e.g. Node 24.x, Python 3.13_ | |
| Package manager | | |
| Databases / services used locally | _e.g. Docker Postgres on port 5432_ | |
| Assistant tool + version | _e.g. Claude Code 2.x_ | |
| Where secrets live | _paths only, never values_ | |

## Commands

| What | Command | Notes |
|---|---|---|
| Install | | |
| Run locally | | |
| Build | | |
| Test | | |
| Lint / typecheck | | |

## Deployments and outside services
_Where it runs (hosting, domains), who can deploy, and which accounts it uses. Account names only._

## Other machines
_Add a section per machine if the project is worked on from more than one._
