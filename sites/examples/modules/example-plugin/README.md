# example-plugin

A plugin, also called a service module (D-019, [writing a plugin](../../../../docs/modules/writing-a-plugin.md)): it runs in its own container and the hub shows its panel in a frame. Used by CI and the tests, and a starting point for a real plugin.

- `module.toml`: `[hub] mode = "service"`, the address of its service and one panel.
- `compose.yml`: a prebuilt image (Python from AWS's public mirror), its app folder read-only, only its own settings.
- `app/server.py`: a standard-library web server with `/panel` and `/api/ping`, plus test paths for the hub proxy check (`/api/headers`, `POST /api/echo`, `/go`); remove those in a real plugin. The hub serves `/m/example-plugin/<path>` from its `/<path>` and `/api/m/example-plugin/<path>` from its `/api/<path>`.

Install it on a server: `corner module install sites/examples/modules/example-plugin --enable`.
