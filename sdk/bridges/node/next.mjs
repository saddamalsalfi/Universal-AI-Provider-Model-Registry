import "server-only";
import { service } from "./service.mjs";

// Invoke on the server, never pass this object to a client component.
export function handlers(authorize) {
  return {
    async GET(req) {
      if (!(await authorize(req))) return new Response(null, { status: 403 });
      return Response.json(await service().models(), {
        headers: { "Cache-Control": "private, no-store" },
      });
    },
    async POST(req) {
      if (!(await authorize(req))) return new Response(null, { status: 403 });
      const { text } = await req.json();
      return Response.json(await service().chat(text));
    },
  };
}
