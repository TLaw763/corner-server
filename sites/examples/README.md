# Example sites

Sample installs for tests and CI. **Never a real install**: no real addresses, names or secrets.

| Folder | What it shows |
|---|---|
| `two-modules/` | two modules where one requires a capability of the other, the `imac` hardware profile, a `map` and `list` setting, and a site name with `'` and `$` (checks env-file quoting) |
| `minimal/` | one module on, one turned off with `enabled = false` |
| `modules/` | the example modules both sites use (found through `[site] module_paths`) |

Try it from the repo root:

```bash
cli/bin/corner check --site sites/examples/two-modules/site.toml
cli/bin/corner render --site sites/examples/two-modules/site.toml --out /tmp/corner-example
docker compose --env-file /tmp/corner-example/corner.env -f /tmp/corner-example/compose.generated.yml config
```
