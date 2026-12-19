export type Channel = "chat" | "system";
export type Scope =
  | { type: "all" }
  | { type: "group"; group_id: string }
  | { type: "selected"; target_ids: string[] }
  | { type: "model"; target_id: string };
export interface Model {
  target_id: string;
  model: string;
  operation: string;
  channel: Channel;
  default: boolean;
}
export interface Check {
  mode: "both" | "connect" | "use";
  scope: Scope;
  operation?: string;
  limits?: { budget_usd?: string; max_requests?: number };
  dry_run?: boolean;
}
export interface Result {
  target_id: string;
  operation: string;
  output: string | number[] | object;
  trace_id: string;
}
export interface Run {
  id: string;
  state: string;
  results: {
    target_id: string;
    stage: string;
    status: string;
    reason: string;
  }[];
}
export class RegistryClient {
  #url: string;
  #token: string;
  constructor(url: string, token: string) {
    const u = new URL(url);
    if (
      !(
        u.protocol === "https:" ||
        (u.protocol === "http:" &&
          ["127.0.0.1", "localhost"].includes(u.hostname))
      ) ||
      u.username ||
      u.password ||
      u.search ||
      u.hash
    )
      throw Error("UNTRUSTED_DESTINATION");
    this.#url = u.href.replace(/\/$/, "") + "/v1/";
    this.#token = token;
  }
  async request<T>(
    method: string,
    path: string,
    payload?: unknown,
    key?: string,
  ): Promise<T> {
    if (
      !/^[a-zA-Z0-9_./?=&%-]+$/.test(path) ||
      path.includes("..") ||
      path.startsWith("/")
    )
      throw Error("INVALID_PATH");
    const headers: Record<string, string> = {
      Authorization: "Bearer " + this.#token,
      "Content-Type": "application/json",
    };
    if (key) headers["Idempotency-Key"] = key;
    const res = await fetch(this.#url + path, {
      method,
      headers,
      body: payload === undefined ? undefined : JSON.stringify(payload),
      redirect: "error",
      signal: AbortSignal.timeout(65000),
    });
    if (!res.ok) throw Error("HTTP_" + res.status);
    return (await res.json()) as T;
  }
  models(app: string, channel: Channel) {
    return this.request<Model[]>(
      "GET",
      "runtime/models?" + new URLSearchParams({ app, channel }),
    );
  }
  invoke(
    app: string,
    channel: Channel,
    operation: string,
    text: string,
    target_id?: string,
  ) {
    return this.request<Result>("POST", "runtime/invoke", {
      app,
      channel,
      operation,
      text,
      target_id,
    });
  }
  check(input: Check, key?: string) {
    return this.request<Run>("POST", "checks", input, key);
  }
  run(id: string) {
    return this.request<Run>("GET", "checks/" + encodeURIComponent(id));
  }
}
