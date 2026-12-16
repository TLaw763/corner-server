# Session notes: 2026-12-13 bootstrap

Moved from `context/SESSION-HANDOFF.md` on 2026-12-16.

### 2026-12-13: bootstrap (fedora)

**Shipped**
- Repo created (private TLaw763/corner-server), project kit, registered in the project registry.
- Scope, decisions D-001 to D-014, ADR-0001/0002, architecture, roadmap, tracker (commits on `main`).

**Verified**
- Clarence read-only look: 12 containers up, live compose identical to media-imac `compose/docker-compose.yml` at 580ec5c.

**Not verified**
- Nothing built yet.

**Owner decisions** (also in the register)
- D-010: chose "Hybrid" after asking how a rewrite would affect Clarence.
- D-011/D-014: "the other server will also be an imac that is also running debian os just like how clarence is setup".
- D-012 deferred, R-004: "get the project to a place that clarence corner can start migrations without interrupting the existing setup… as little friction for them as possible".
- D-013: manual update. D-002: prebuilt image. D-008: private, the two of them. Clarence's owner has agreed to the migration.

**Later the same session**
- T-002 inventory written (`docs/inventory.md`, from media-imac `ede9bfc`): not yet reviewed by the owner.
- Rules R-001 to R-003 confirmed: "keep the default rules".
- D-015: "private storefront for now, design it to go public later". D-016 setup wizard: "Would it be possible to include a setup wizard for the module setups?"

- D-017: "can we have it do a network scan and pre fill the questions with the default setup suggestions. the terminal version is perfect."
- ADR-0003 written (Proposed): module.toml, settings schema → hub wizard + `corner setup`, `corner scan`, packs + private catalog `TLaw763/corner-packs` (not created), host bridge. Not reviewed yet.
- Owner: "I will confirm the other items once I get home."

**Open / next**
- Owner review of inventory + ADR-0003, T-007, D-005; then T-004.
