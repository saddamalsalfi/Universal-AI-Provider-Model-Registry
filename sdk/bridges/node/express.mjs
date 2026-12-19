import { Router } from "express";
import { service } from "./service.mjs";
export function router(authorize) {
  const api = Router();
  api.use(authorize);
  api.get("/chat-models", async (req, res, next) => {
    try {
      res.json(await service().models());
    } catch (e) {
      next(e);
    }
  });
  api.post("/chat", async (req, res, next) => {
    try {
      res.json(await service().chat(req.body.text));
    } catch (e) {
      next(e);
    }
  });
  return api;
}
