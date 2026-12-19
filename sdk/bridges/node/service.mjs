import { RegistryClient } from "./dist/index.js";
export function service(env = process.env) {
  const app = env.UAIREG_APP_ID;
  if (!app || !env.UAIREG_API_KEY) throw Error("Missing UAIREG configuration");
  const client = new RegistryClient(env.UAIREG_URL, env.UAIREG_API_KEY);
  return Object.freeze({
    models: (channel = "chat") => client.models(app, channel),
    chat: (text, target) => client.invoke(app, "chat", "chat", text, target),
    embeddings: (text, target) =>
      client.invoke(app, "system", "embeddings", text, target),
  });
}
