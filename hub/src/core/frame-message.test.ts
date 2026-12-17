import { describe, expect, it } from "vitest";
import { MAX_HEIGHT, MIN_HEIGHT, clampHeight, isResizeFrom } from "./frame-message";

describe("isResizeFrom", () => {
  const frame = {};
  it("takes a resize from its own frame", () => {
    expect(isResizeFrom({ source: frame as MessageEventSource, data: { type: "corner:resize", height: 300 } }, frame)).toBe(300);
  });
  it.each([
    ["another window", { source: {} as MessageEventSource, data: { type: "corner:resize", height: 300 } }],
    ["no frame yet", { source: null, data: { type: "corner:resize", height: 300 } }],
    ["another type", { source: frame as MessageEventSource, data: { type: "other", height: 300 } }],
    ["a string height", { source: frame as MessageEventSource, data: { type: "corner:resize", height: "300" } }],
    ["Infinity", { source: frame as MessageEventSource, data: { type: "corner:resize", height: Infinity } }],
    ["no data", { source: frame as MessageEventSource, data: null }],
  ])("ignores %s", (_name, event) => expect(isResizeFrom(event, _name === "no frame yet" ? null : frame)).toBeNull());
});

describe("clampHeight", () => {
  it("caps at both ends", () => {
    expect(clampHeight(99_999)).toBe(MAX_HEIGHT);
    expect(clampHeight(-5)).toBe(MIN_HEIGHT);
    expect(clampHeight(250.4)).toBe(250);
  });
});
