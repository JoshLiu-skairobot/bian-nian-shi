import { describe, expect, it } from "vitest";
import { WebSocketDialPlan } from "./useWebSocket";

describe("WebSocketDialPlan", () => {
  it("cycles through candidates and returns to retrying when none remain", () => {
    const plan = new WebSocketDialPlan(["url-a", "url-b"]);

    expect(plan.currentUrl).toBe("url-a");
    expect(plan.connectionState).toBe("connecting");

    expect(plan.advanceOnFailure(false)).toBe(true);
    expect(plan.currentUrl).toBe("url-b");
    expect(plan.connectionState).toBe("connecting");

    expect(plan.advanceOnFailure(false)).toBe(true);
    expect(plan.connectionState).toBe("retrying");
    expect(plan.currentUrl).toBe("url-a");
  });

  it("resets to first candidate and connecting state", () => {
    const plan = new WebSocketDialPlan(["one", "two"]);
    plan.advanceOnFailure(false);
    plan.advanceOnFailure(false);
    expect(plan.connectionState).toBe("retrying");

    plan.reset();
    expect(plan.currentUrl).toBe("one");
    expect(plan.connectionState).toBe("connecting");
  });

  it("marks connected and retrying states appropriately", () => {
    const plan = new WebSocketDialPlan(["single"]);
    plan.markConnected();
    expect(plan.connectionState).toBe("connected");

    plan.markRetrying();
    expect(plan.connectionState).toBe("retrying");

    plan.reset();
    expect(plan.connectionState).toBe("connecting");
  });

  it("resets back to retrying and first candidate after a disconnect that happened after a successful connection", () => {
    const plan = new WebSocketDialPlan(["primary", "secondary"]);
    plan.markConnected();

    const rotated = plan.advanceOnFailure(true);
    expect(rotated).toBe(true);
    expect(plan.currentUrl).toBe("primary");
    expect(plan.connectionState).toBe("retrying");
  });

  it("can mark connecting when preparing the next attempt", () => {
    const plan = new WebSocketDialPlan(["solo"]);
    plan.markRetrying();

    plan.markConnecting();
    expect(plan.connectionState).toBe("connecting");
  });
});
