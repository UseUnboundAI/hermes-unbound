# Unbound AI for Hermes Agent

Choose **Unbound AI** in Hermes and use your own account for chat, streaming and tool calls. Hermes sends requests directly to `https://api.useunbound.ai/v1`. The provider ID is `unbound`. This package uses the public Hermes Python SDK and requires Hermes Agent 1.1.2 or later.

## Install

Run this command in a terminal with Hermes installed.

```sh
hermes plugins install UseUnboundAI/hermes-unbound
```

Review the source and the permissions Hermes shows before installing. Use `--ref` with a reviewed 40-character commit ID to pin a revision. For multiple agents, install and configure the plugin separately in each agent's profile.

For a local installation, copy this directory to `$HERMES_HOME/plugins/model-providers/unbound/`. The default home is `~/.hermes`. Keep `plugin.yaml` and `__init__.py` at the root of that directory. Install a single copy per profile.

## Connect an account

1. [Create an Unbound API key](https://useunbound.ai/settings/api/keys?utm_source=hermes-agent&utm_medium=plugin&utm_campaign=unbound&utm_content=readme). Give it access to `models` and `chat`. Choose a spending limit appropriate for this agent.
2. Run `hermes model` and select **Unbound AI**. The same picker is available in **Model & Provider** during `hermes setup`, or directly via `hermes setup model`.
3. Enter your key at the masked `UNBOUND_API_KEY` prompt if you have not already supplied it during installation. Hermes can also read that variable from the active profile's environment. Keep the default base URL.
4. Pick a model from your account. To switch in a chat, type `/model unbound:MODEL_ID` with the exact ID from the picker. For a single session use `hermes chat --provider unbound -m MODEL_ID`.

Keep secrets out of prompts, screenshots, shell history and source control. Hermes manages saved keys in the active profile. Revoke an exposed key on the API keys page.

## What the agent can do

- Review a diff you are allowed to share and explain which tests cover it.
- Compare two public API specifications and draft a migration checklist.
- Use an approved read-only tool to list files in a sample project, then summarize the directory structure.

Hermes controls tool execution and approval. Review tool requests before granting access. Only send information you are authorized to share with the selected model.

## Model availability, limits and cost

The plugin requests [the model list](https://useunbound.ai/docs/api/list-models?utm_source=hermes-agent&utm_medium=plugin&utm_campaign=unbound&utm_content=catalog) with your key. It offers non-simulated chat models that advertise both streaming and tools. Vision and reasoning depend on the selected model. The plugin forwards a supported reasoning effort only when requested on a reasoning model. It keeps the catalog in memory for up to five minutes per credential. Hermes may also cache picker entries. Run `hermes model --refresh` to refresh the list.

The model's `context_length` informs Hermes context management. Its native `max_output_tokens` is a capability, never a default request size. The plugin passes through explicit output budgets and adds no token limit or history trimming. Hermes manages conversation compaction. The API currently accepts up to 1,000 messages and a 4 MiB JSON body per chat request. Native context, output, rate, account balance and API key limits still apply.

Chat, tool follow-ups and auxiliary requests may incur charges. Hermes can show an estimated USD amount using reported token counts and the model's retail rates. Cached input and reasoning are counted once. A supplied charge receipt takes precedence. Missing or ambiguous rates yield `n/a`. Consult [Unbound pricing](https://useunbound.ai/pricing?utm_source=hermes-agent&utm_medium=plugin&utm_campaign=unbound&utm_content=pricing) and your account for actual charges.

## Data and permissions

The plugin uses the active profile's `UNBOUND_API_KEY` as a bearer credential on `GET /models`. Hermes uses it on `POST /chat/completions`. Chat requests can include history, instructions, tool schemas and results, and supported attachments. Unbound routes requests to the backend serving your chosen model. Check the model's privacy terms before sharing sensitive content. The plugin adds no tools, approval overrides, telemetry, background jobs, shell commands, credential files or self-updates. UTM tags are confined to human-facing links.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Provider missing | Confirm the Hermes version, active profile, plugin folder and enabled state. |
| Empty picker | Check key permissions and connectivity, then refresh. A model without streaming or tools is excluded. |
| 401 or 403 | Replace a revoked key or enable the required API scopes. |
| 402 or 429 | Check balance, key limits or rate limits. Respect any retry delay. |
| A stream ends early | Check the error and account activity before retrying a billable request. |

Developers can run `hermes plugins manifest . --check` and `hermes plugins validate . --require-sdk --install-deps` in a trusted checkout. See the [Hermes SDK guide](https://hermesagent.com/docs/developer-guide/plugins/sdk-guide) and [provider guide](https://hermesagent.com/docs/developer-guide/model-provider-plugin).
