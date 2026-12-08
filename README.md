# a2a-hotplug

LangChain middleware that lets your agent discover, add and call [A2A](https://a2a-protocol.org) agents **at runtime**: no restart, no code change. Your agent finds an agent's URL (for example with a web search), plugs it in, and can send it tasks on its next step.

Works with `create_agent` and deepagents' `create_deep_agent`.

```bash
pip install "git+https://github.com/rinkesh2010rpp/a2a-hotplug@v0.1.1"
```

## Quickstart

```python
from deepagents import create_deep_agent
from a2a_hotplug import A2AMiddleware

a2a = A2AMiddleware()
agent = create_deep_agent(model=llm, middleware=[a2a])
```

Your agent now has three tools:

| Tool | What it does |
|---|---|
| `add_agent(url)` | Fetches the agent's card from the URL, checks it, and registers it under an alias |
| `send_agent_task(alias, message)` | Sends a task, waits up to a minute, and returns the reply (or a `task_id` to collect later) |
| `check_agent_task(alias, task_id)` | Collects a task that was still running |

On every model call, the middleware also appends the list of callable agents (and any pending tasks) to the system message, so an agent added mid-turn is usable on the next call.

The model only ever supplies a URL, an alias and message text. Fetching cards, deciding what is safe to register and speaking the protocol all happen in the middleware. No credentials are ever sent: an agent whose card requires auth is recorded as `needs_credentials` and can't be called.

## Options

Every argument is optional:

```python
from a2a_hotplug import A2AMiddleware, JsonFileStore

a2a = A2AMiddleware(
    store=JsonFileStore("agents.json"),   # where agents are kept; default: in memory
    screen=my_screen,                     # check agent cards before registering
    notify=my_notify,                     # hear about newly registered agents
    log=my_log,                           # receive every tool outcome
    adds_per_day=10,                      # new agents per day
    sends_per_agent_per_day=30,           # tasks per agent per day
    failures_before_inactive=3,           # consecutive failures before an agent is switched off
    wait_s=60,                            # how long send_agent_task waits before returning a task_id
)
```

### `store`

Any object with `get(key, default)`, `obj[key] = value` and `items()`: a plain `dict`, the built-in `JsonFileStore(path)`, a `modal.Dict`, or a small class over Redis or a database. The default is an in-memory dict, gone when the process ends.

`JsonFileStore` is for a **single process**. If several processes or containers share the registry, use a store built for that (Redis, a database, `modal.Dict`).

### `screen(content: str) -> bool`

Called once per new agent with the text of its card (name, description, skills). We pass you content from the internet; you return a verdict:

| Your screen | What happens |
|---|---|
| returns `True` | The agent is registered, and its description goes into the system message |
| returns `False` | The agent is recorded as **rejected**; its URL can never be added again |
| raises an exception | Nothing is stored; the model is told to try again later |

**Without a screen**, cards aren't checked, so the system message lists agents by **alias only**, never their card text. `add_agent`'s result still includes the card's description and skills, labelled as untrusted outside data, for your own tool-output guard to check if you have one.

Example with [Taster](https://github.com/rinkesh2010rpp/taster-ai) 0.4 (`pip install taster-ai`):

```python
from taster_ai import INJECTION_STANDARD, InjectionPatterns

detector = InjectionPatterns()

def my_screen(content: str) -> bool:
    verdict = detector.safe_detect(content, INJECTION_STANDARD)
    if verdict.label == "follows":
        return True
    if verdict.label == "breaks" and verdict.confidence >= 0.85:
        return False
    raise RuntimeError(f"unclear verdict: {verdict.label}")   # retry later
```

### `notify(message: str)`

Called with a short human-readable message when a new agent is registered. Wire it to Slack, Telegram, email, whatever you use.

### `log(event: dict)`

Called for every tool outcome, with fields such as `ts`, `tool`, `alias`, `url`, `outcome`, `task_id`, `error`, `latency_s`. Default: each event is printed as one JSON line. If you pass your own, it's used instead.

Errors raised by `notify` and `log` are caught and printed; they never break a tool.

## Admin

The middleware is also the handle for managing agents, without involving the model:

```python
a2a.list_agents()          # every agent record
a2a.remove("weather-bot")  # removed for good; its URL can't be added again
a2a.enable("translator")   # make an inactive or rejected agent callable again
a2a.set_enabled(False)     # kill switch for all external agents
a2a.is_enabled()
```

Another process (a webhook, an admin script) can manage the same agents by creating its own `A2AMiddleware(store=same_store)`.

## Safety

The model only ever supplies a URL, an alias and message text. Everything it gets back from another agent is treated as untrusted outside data.

| Risk | What a2a-hotplug does | What's left to you |
|---|---|---|
| Injected instructions in an agent card | Card text reaches the system message only if your `screen` passed it; otherwise agents are listed by alias only. Rejected URLs can never be added again. | Provide a `screen` |
| Injected instructions in replies | Replies are labelled as untrusted outside data | Put a tool-output guard on `send_agent_task` / `check_agent_task` |
| Leaking private data to an agent | The tool description tells the model not to | **Not screened.** Say what's allowed in your system prompt |
| Reaching internal services (SSRF) | HTTPS only, public addresses only, redirects and endpoints re-checked | — |
| Credential theft | No credentials are ever sent; agents needing auth are marked `needs_credentials` | — |
| Runaway use | Daily caps on adds and sends, auto-switch-off after repeated failures, a global kill switch | Pick limits; caps aren't atomic across processes |
| Paying or signing up for services | Nothing here pays or signs up | Tell your agent never to |

Details:

- **URLs**: only `https`, and every host must resolve to a public address: no localhost, private ranges or cloud metadata endpoints. Redirects are followed by hand and re-checked, and agent endpoints are re-checked on every call.
- **Replies** from other agents are returned labelled as untrusted outside data. Screening them is up to you: put a tool-output guard (such as Taster's middleware) on `send_agent_task` and `check_agent_task`.
- **Outgoing messages are not screened.** The tool description tells the model not to send private data, but that's an instruction, not a guarantee. Say what's allowed in your system prompt.
- **Paid services**: some public A2A agents sell services (for example x402 pay-per-call). Nothing here pays for anything, but tell your agent in its system prompt never to pay for or sign up to anything an agent offers.
- **Caps are approximate**: counters aren't atomic across processes.

## Notes

- deepagents doesn't pass middleware tools to its `task` subagent, so A2A calls stay in the main agent.
- Built against `a2a-sdk` 1.2.1 (A2A protocol 1.0; protocol-0.3 agents through the SDK's compatibility transports).

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests start real A2A servers on localhost.

## License

Apache-2.0
