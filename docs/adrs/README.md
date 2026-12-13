# Architecture decision records (ADRs)

An ADR is the long-form version of a decision-register row, for decisions that are **architectural or expensive to reverse**: the stack, data storage, hosting, auth, how it's distributed.

- File name: `NNNN-short-title.md`, numbered in order (`0001-…`). Copy [0000-template.md](0000-template.md).
- Link each ADR from its row in `../decision-register.md`, and the row from the ADR.
- ADRs are never deleted. If one is replaced, set it to `Superseded by NNNN` and write the new one.

| ADR | Title | Status | Decision |
|---|---|---|---|
| _none yet_ | | | |

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modules-and-stack.md) | Core + modules on Clarence's stack, features ported from Clarence | Accepted |
| [0002](0002-install-data.md) | Install data in one folder outside the repo | Accepted |
| [0003](0003-module-contract-wizard-packs.md) | Module contract, setup wizard with network scan, packs | Proposed |
