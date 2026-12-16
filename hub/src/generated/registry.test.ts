import { describe, expect, it } from "vitest";
import { registry } from "./registry";

describe("generated registry", () => {
  it("every hub part exports the id of the module it belongs to", () => {
    for (const [id, mod] of Object.entries(registry)) {
      expect(mod.id, `modules/${id}: hub part exports id '${mod.id}'`).toBe(id);
    }
  });
});
