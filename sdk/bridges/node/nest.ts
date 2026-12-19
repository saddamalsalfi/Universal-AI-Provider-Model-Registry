import { Injectable } from "@nestjs/common";
import { RegistryClient } from "./dist/index.js";
@Injectable()
export class UairegService {
  private readonly api = new RegistryClient(
    process.env.UAIREG_URL!,
    process.env.UAIREG_API_KEY!,
  );
  private readonly app = process.env.UAIREG_APP_ID!;
  models() {
    return this.api.models(this.app, "chat");
  }
  chat(text: string) {
    return this.api.invoke(this.app, "chat", "chat", text);
  }
}
