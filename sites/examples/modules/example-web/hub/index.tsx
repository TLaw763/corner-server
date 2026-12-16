// Example built-in hub part (T-005): one panel and one API route.
import type { HubModule } from "@corner/hub";

const exampleWeb: HubModule = {
  id: "example-web",
  panels: [
    {
      id: "greeting",
      title: "Example web page",
      render: ({ settings, site }) => (
        <p data-testid="example-web-greeting">
          {String(settings.greeting ?? "Hello")} from {site.name}
        </p>
      ),
    },
  ],
  api: [
    {
      method: "GET",
      path: "ping",
      handler: (_request, { settings }) => Response.json({ ok: true, port: settings["web.port"] }),
    },
    {
      method: "GET",
      path: "echo/:word",
      handler: (_request, { params }) => Response.json({ word: params.word }),
    },
  ],
};

export default exampleWeb;
