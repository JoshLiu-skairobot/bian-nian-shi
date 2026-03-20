import { describe, expect, it } from "vitest";
import { buildBaseCandidates } from "./base";

describe("buildBaseCandidates", () => {
  it("tries current host first, then localhost and 127.0.0.1", () => {
    const result = buildBaseCandidates({
      protocol: "http:",
      hostname: "localhost",
      port: "8000",
      suffix: "/api/v1",
    });

    expect(result).toEqual([
      "http://localhost:8000/api/v1",
      "http://127.0.0.1:8000/api/v1",
    ]);
  });

  it("keeps explicit env host first and still adds loopback fallbacks", () => {
    const result = buildBaseCandidates({
      protocol: "ws:",
      hostname: "devbox",
      port: "8000",
      suffix: "/ws",
      envHost: "192.168.1.8",
    });

    expect(result).toEqual([
      "ws://192.168.1.8:8000/ws",
      "ws://devbox:8000/ws",
      "ws://localhost:8000/ws",
      "ws://127.0.0.1:8000/ws",
    ]);
  });
});
