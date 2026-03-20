interface BuildBaseCandidatesOptions {
  protocol: string;
  hostname: string;
  port: string;
  suffix: string;
  envHost?: string;
}

function getBrowserHostname(): string {
  if (typeof window === "undefined") {
    return "127.0.0.1";
  }

  const { hostname } = window.location;
  return hostname || "127.0.0.1";
}

function getBackendPort(): string {
  const envPort = import.meta.env.VITE_BACKEND_PORT;
  if (typeof envPort === "string" && envPort.trim()) {
    return envPort.trim();
  }
  return "8000";
}

function getBackendHost(): string {
  const envHost = import.meta.env.VITE_BACKEND_HOST;
  if (typeof envHost === "string" && envHost.trim()) {
    return envHost.trim();
  }
  return getBrowserHostname();
}

function uniqueHosts(hosts: string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];

  for (const host of hosts) {
    const normalized = host.trim();
    if (!normalized || seen.has(normalized)) {
      continue;
    }
    seen.add(normalized);
    result.push(normalized);
  }

  return result;
}

export function buildBaseCandidates({
  protocol,
  hostname,
  port,
  suffix,
  envHost,
}: BuildBaseCandidatesOptions): string[] {
  const hosts = uniqueHosts([
    envHost ?? "",
    hostname,
    "localhost",
    "127.0.0.1",
  ]);
  return hosts.map((host) => `${protocol}//${host}:${port}${suffix}`);
}

export function getApiBaseCandidates(): string[] {
  const protocol = typeof window !== "undefined" && window.location.protocol === "https:"
    ? "https:"
    : "http:";
  return buildBaseCandidates({
    protocol,
    hostname: getBrowserHostname(),
    port: getBackendPort(),
    suffix: "/api/v1",
    envHost: getBackendHost(),
  });
}

export function getWsBaseCandidates(): string[] {
  const protocol = typeof window !== "undefined" && window.location.protocol === "https:"
    ? "wss:"
    : "ws:";
  return buildBaseCandidates({
    protocol,
    hostname: getBrowserHostname(),
    port: getBackendPort(),
    suffix: "/ws",
    envHost: getBackendHost(),
  });
}
