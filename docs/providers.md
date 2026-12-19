# Providers and adapter authoring

**0.2.0**: [Full directory, coverage and approval states](catalog.md). The following table describes the first 19 protocol definitions (including the simulator), not the total public directory.

Catalog review: **2026-12-18 UTC**. The linked references are protocol sources, not evidence of an account entitlement. No private account or live vendor request was used. The registry records the owner, text logo, URLs, auth fields, transport, paging, adapter minimum, and review metadata. Prices and quotas are account-specific. A compatible endpoint is not a promise that every operation, model or extension works.

| ID | Reference | Implemented routing | Verification |
|---|---|---|---|
| `mock` | Local simulator — In-process two-page list | Model read; deterministic probes and failures | Full offline lifecycle |
| `openai` | [OpenAI](https://platform.openai.com/docs/api-reference/models/list) | GET models + metadata; chat, embeddings | Mock wire |
| `gemini` | [Gemini](https://ai.google.dev/api/models) | pageToken + metadata; generateContent, embedContent | Mock wire |
| `anthropic` | [Claude](https://platform.claude.com/docs/en/api/models/list) | after_id + metadata; messages | Mock wire |
| `ollama` | [Ollama](https://docs.ollama.com/api/tags) | Loopback tags, show; chat, embed | Mock wire |
| `compatible` | [OpenAI-compatible](https://platform.openai.com/docs/api-reference/models/list) | Exact HTTPS allowlist; list, shared evidence, chat/embeddings | Mock wire |
| `azure` | [Azure OpenAI](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/api-version-lifecycle) | Resource option, api-key, manual deployment ID, v1 | Configured |
| `bedrock` | [Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_ListFoundationModels.html) | Region, AWS SDK SigV4, list foundation models, Converse text | Cloud extra |
| `vertex` | [Vertex AI](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/start/openai) | Project + region, ADC OAuth, manual model ID, OpenAI-compatible endpoint | Cloud extra |
| `deepseek` | [DeepSeek](https://api-docs.deepseek.com/api/list-models) | List + shared evidence, compatible chat | Configured |
| `mistral` | [Mistral](https://docs.mistral.ai/api/endpoint/models) | List + shared evidence, compatible chat | Configured |
| `cohere` | [Cohere](https://docs.cohere.com/docs/compatibility-api) | Compatibility endpoint, manual model | Configured |
| `xai` | [xAI](https://docs.x.ai/developers/rest-api-reference/inference/models) | List + shared evidence, compatible chat | Configured |
| `groq` | [Groq](https://console.groq.com/docs/openai) | OpenAI v1 prefix, list + shared evidence | Configured |
| `openrouter` | [OpenRouter](https://openrouter.ai/docs/api-reference/list-available-models) | List + shared evidence, routing controlled by external host | Configured |
| `huggingface` | [Hugging Face](https://huggingface.co/docs/inference-providers/en/index) | Router, list + shared evidence | Configured |
| `qwen` | [Qwen](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope) | Singapore workspace option; manual model | Configured |
| `nvidia` | [NVIDIA](https://docs.api.nvidia.com/nim/reference/llm-apis) | Integrate API, manual model | Configured |
| `lmstudio` | [LM Studio](https://lmstudio.ai/docs/developer/openai-compat) | Loopback :1234, list + shared evidence | Configured |

Additional templates:

| ID | Routing and protocol sources | Status |
|---|---|---|
| togetherai | [Together API](https://docs.together.ai/docs/openai-api-compatibility), [GET models](https://docs.together.ai/reference/models-1) | Compatible chat, configured |
| fireworks-ai | [Fireworks inference](https://docs.fireworks.ai/tools-sdks/openai-compatibility) | Manual model, compatible chat |
| perplexity | [Perplexity Sonar](https://docs.perplexity.ai/guides/chat-completions-guide) | Manual model, compatible chat |
| cerebras | [Cerebras inference](https://inference-docs.cerebras.ai/resources/openai) | Configured, compatible chat |

**Configured** means a profile maps to an implemented protocol; service-specific calls were not verified. Mock wire tests validate request URL, auth header choice, list parsing and one chat reply, not a live key. ADC and the AWS credential chain are host-bound. Isolate different cloud identities with **separate processes**; rotating the host identity requires an explicit connection rotation. The gateway does not implement a browser OAuth flow. For services without a supported list, register the deployment/model through `models manual`; a general list test is not available for those routes. For deployments use one connection per resource/project/region. Never infer a vendor from an API-key prefix.

Wire details: [OpenAI chat](https://platform.openai.com/docs/api-reference/chat/create), [embeddings](https://platform.openai.com/docs/api-reference/embeddings/create), [Gemini generation](https://ai.google.dev/api/generate-content) and [embeddings](https://ai.google.dev/api/embeddings), [Claude messages](https://platform.claude.com/docs/en/api/messages/create), [Ollama chat](https://docs.ollama.com/api/chat) and [embed](https://docs.ollama.com/api/embed), [Bedrock Converse](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html).

## New compatible provider

1. Review the owner and data boundary; select a fixed HTTPS base path, official docs and evidence type. Check TLS, rate limits, redirects, pagination, error bodies, token limits and account billing.
2. For a one-off use the compatible profile with an exact trusted base URL and `--option endpoint=...`. For distribution prepare a declarative overlay, not executable code:

~~~json
{"version":2,"providers":[{"provider_id":"studio","name":"Studio","owner":"Example","endpoint":"https://registry-provider.example/v1","docs_url":"https://registry-provider.example/docs"}]}
~~~

3. The registry publisher signs the exact file bytes using its independent Ed25519 signing system. Provision the trusted public key independently; install via `providers update FILE --signature FILE.sig` (raw 64-byte signature). Overlay IDs cannot replace a built-in. Updates replace the overlay set. Rollback is one level, retains the anti-replay version watermark and does not retarget existing credentials. Test with the signed-overlay contract test.
4. For a distinct protocol, add reviewed code to the adapter/transport boundary and the built-in [definitions](../uaireg/providers.json); extend [the schema](../contracts/v1/provider.schema.json), fixture tests and the review matrix. Do not accept adapter source, arbitrary headers or templated secret URLs in manifests.
5. Document only independently checked operations. Mark ambiguous metadata unknown; infer explicit account use from validated output, not HTTP 200. An HTTP 403 on metadata can coexist with successful inference. Never use production data or trigger training as a probe.
