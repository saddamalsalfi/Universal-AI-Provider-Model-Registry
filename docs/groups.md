# Smart groups · المجموعات التلقائية

Open **Groups** to browse the models registered in this workspace. Search in Arabic or English, filter by category, hide empty groups, or select a card to open its members in Model registry. Use the heart for Favorites and the bookmark for Saved for later. The gold star is a different control: it chooses a default for a channel.

![Automatic groups in the desktop panel](images/groups-en.png)

## Membership semantics

The 38 fixed groups always exist. Company, provider and account groups are added for non-deleted connections, including connections with no models. These are views of registered targets, not the public catalog. A target ID belongs to a single connection. Counts can overlap: a text model can also support image input, code, reasoning and tools. A group count is not a count of distinct underlying model families.

| Category | Semantics |
| --- | --- |
| Company / provider / account | Service operator from the registered connector, provider ID, and the individual named connection. The service operator is not necessarily the model developer. |
| Type | Text, code, image, video, speech, transcription, vision, embeddings, live, translation, research, music, other. Input/output data and operation are combined with indicative name/family patterns. A coding label is a discovery aid, not a benchmark or evidence of permission. |
| Price | Free requires explicit zero rates for both input and output (only input for embeddings). A positive rate is paid. Missing or incomplete rates without a known positive price stay unknown. Uses model metadata at import or discovery, not a free account tier, quotas, billing policy or a guarantee about other fees. |
| Connection | A model is connected only after a current reachable result for the current credentials and configuration. A provider listing alone is separate. There are groups for untested and failed/expired connections. Reopen or refresh the view for updated evidence. No background probes. |
| Activation | Usable now, effective System, effective Chat, all active, available but not active, and defaults. Only visible applications and effective approvals count. Membership grants no access. |
| Preferences | Per actor in a profile. The desktop panel uses the local actor. For separate people, assign distinct authenticated actor IDs. Preferences do not set defaults, change activation revisions, or add billable work. |
| Capabilities | Reasoning, tool calls, multimodal input, context of 128,000 tokens or more, and local hosting. |
| Health | Untested usability, attention required, expired evidence, rate or quota limits, and pending cost approval. Previously skipped checks remain distinct from successful evidence. |
| Custom | Manually saved IDs and existing dynamic filters continue to work. Automatic definitions cannot be edited or deleted through the custom-group endpoints. |

## API and command line

- GET /v1/groups lists automatic and custom descriptors with id, category, automatic, label.en, label.ar and count. Automatic groups also have a stable key. Use the returned id: a pre-existing custom name takes precedence over the new auto. namespace. GET /v1/activations returns both groups and targets from one snapshot. Each target includes groups and the current actor's preferences.
- PUT /v1/targets/{id}/preferences uses a strict body such as `{"kind":"favorite","enabled":true}`. Supported kinds: favorite and later. Owner, admin or operator. The actor comes from the authenticated registry, never the input.
- Check scope: `{"type":"group","group_id":"auto.connection.reachable"}`. Optional expected contains the visible member IDs (1–5000). The panel supplies them for group previews and runs. Changed membership fails with GROUP_CHANGED. Unknown or empty groups never become an all-model request. A started check retains its frozen target IDs even if the group changes.
- The new views require no storage migration, extra secrets, cron job or API key. The profile stores only changed preferences. Refreshing a group does not discover public models, perform inference, approve spending, or turn on any channel.

~~~powershell
.\.venv\Scripts\python.exe -m uaireg group list --profile workspace --lang ar
.\.venv\Scripts\python.exe -m uaireg models list --group auto.type.text --profile workspace
.\.venv\Scripts\python.exe -m uaireg preference favorite TARGET_ID on --profile workspace
.\.venv\Scripts\python.exe -m uaireg preference later TARGET_ID off --profile workspace
.\.venv\Scripts\python.exe -m uaireg check connect --group auto.personal.favorite --dry-run --profile workspace
~~~

Replace TARGET_ID with a registered target ID, not a public model name. [Arabic guide](guide.ar.md) · [OpenAPI](../contracts/v1/openapi.json) · [Tests](../tests/test_groups.py).
