# Vision

## Distilled

**What this is.** A hand-written Python utility for managing **context**: chat-completions `messages`
arrays and their history. It works across any provider or service that has adopted the
chat-completions shape, including non-LLM systems such as Cloudflare AI Search (`/chat/completions`
and `/search`). It is written by hand partly as a Python refresher, and partly because owning the
classes *is* the point. Those classes are the programmable surface for everything below.

**How it should feel.** IPython's interactivity, the *friendly* parts of the friendly interactive
shell (completions, abbreviations, functions, a function path), and the scriptability of a
conventional modern GNU-style CLI. "As compatible as possible" means as far as is reasonable for a
means-to-an-end tool, not award-winning. The primary audience is one human: the author.

**Why context matters.** It is a helper for brainstorming, and a step toward programmatically
writing workflows and custom agent pipelines. A custom RAG is the first project, followed by other
context-engineering work that streamlines software delivery.

**The pipeline it feeds.** The pipeline runs in this order:

1. A frontier model plans and designs the architecture in brainstorming and review sessions.
2. The plan becomes specs.
3. The specs become TODOs and tasks.
4. An agent harness with a QA loop implements the tasks.
5. PR-lifecycle review:
   - pre-open, cross-agent "family" review rounds;
   - the PR opens with findings tracked on a central durable board (Cloudflare DO Workers, relay
     claims, and context);
   - CI/CD is not held up.
6. Humans give the hard look at production, and at staging on bigger systems.

Passing code keeps moving on integration branches, fed by a steady queue of GitHub issues tracked on
the board. The board is for agents first: it is the source of truth across platforms, worktrees,
harnesses, providers, and humans. → **SPEC-01**

**Next for this code.** Make it look and run professionally → **SPEC-02**:

- Organize the modules and split up the long files.
- Logging at one line per entry, separate from optional message echo (to stdout or a file) and from
  a dedicated error file.
- A per-session, timestamped folder with its own files and append-only log and error files, writing
  each message as it arrives.
- No hardcoded system prompt. Values resolve as flag, then env, then interactive prompt, then the
  fallback `"You are a helpful assistant."`.
- Full argparse with aliases.
- Token counts and timing.
- A markdown save that round-trips through load.

Planned after that: an IPython launcher, HTML output, function calling and tools, MCP, FastAPI
backend mode (MCP client and server), and `@` mentions (7 saved conversations with code).

**The real goal: the app *is* the IDE and harness** → **SPEC-03**. The message history carries the
app's own source. The model returns structured output: markdown explanation plus diffs and patches.
The app saves them to a new worktree.

Part II is a multi-component CI/CD agent workflow. The patches are applied, tested, reviewed, and
opened as a PR to `feat/integration`. The user "relaunches to update", and the next version of the
program, written during a conversation with the current version, is running.

## Original brain-dump (2026-12-23, verbatim)

<details>
<summary>Expand</summary>

> ok.. so far this project is inbetween an excersise/expiremnet to refresh myufamiliarily with python code _writing_ (before i forgot it) and an actual need for being able to work with chat-compleations messages objects, arrays and message history accross a wide range of providers and services that have adopted the messages/chatcomp shape-format for interacting with systems that are not traditional llm apis: namely the cf ai_search <base_url>/chat/completions AND <base url>/search.. Starting the process of writing the modules and classes myself also makes up the reason why code this and not jjust use a pre-built tool... The way the utility is designed is too extend the use of the classes, methods and functions that manage the **CONTEXT** i.e. the messages_history, with the power and veritility of custom python and the speed and convienece of an interactive cli thats built for a human user, or more specifically for me as the primary auidence human user.. and also build as many of the interactive features into a more traditional bash/gnu modern cli that takes command line arguments in a way that makes it as compatable as possible (meaning to the level of a conventional modern scriptable cli - not trying to win an award 'as possible' could have been interpreted differnetlhy... what i mean is as is reasonable for the ammount of work/time too added-value fits in to the tolerance for a tool thats a means to end.. Think the features that code and comments already claim to implement eventually meets Ipython --interactive meets the **friendly** interactive shell.. for the friendly and interactive parts and fish still is scripted but there are some user friendly features that are more accessabe - completions, abbr, fishfunc,addfishpath.. actually adding an Ipython() launcher from inside the loop should go on the list of what the roadmap is for this utility.. THe reason its so important to be able to work with the context history the way the python classes do is as a helper tool for brainstorming and moving towards programatically writing workflows and custom agent ppipelines like a custom RAG (as a first project) and other context engenerring projects that streamline the software development delivery pipeline - using a opus-fable-astra-neon-sol level model to create a plan and design an apps architecture during brainstorming sessions and office-hours/plan-eng ceo-design planning and review session.. then turning that plan into specific specs --> specs into todos/tasks --> then a agent-harness/qa-loop --> impentation and then the part ive been working on the pr-lifecycle pre-open cross agent 'family' review rounds then open the PR with findings tracked in  a central durable (cf DO workers + relay claims + context) and then not holding up the PRs CI/CD - only productions deployments or staging on larger projects/bigger arch more users app load/componets etc.. need the hard look and not removing the human from the loop but keeping the code changes that are passing a bar moving on the integration brach(es) and a steady queue of github issues that are tracked by the 'cf DO board/relay - this is for the agents as the primary auidence and provides a source of truth and shared context accross platfoms, worktress enviromnets, harnesses, agents PRs Inference PRoviders even organics and agentic llms/gpts etc.. As for this project... since i finally got my 'vision' manifest -0'd in on one continguous page/buffer lets turn this into the spec ... take this goal and turn it into a plan/roadmap/spec this code needs a TODO.md list to get it out of 'cool its working now..' to organnzied, splitting up longer files into modules, seperating Logging (one line per log entry) from messages optionally being 'echoed' to stdout or a didicated file,  and stderr to a dedicated error file... the default log/error/message_save.json and the temp/history/<file> that writes each messages (switched from the way it logs them in the loop now) all need serializatio file naming using the std systime format (or some version of that) so each session writes its own files + folder + both + append only log + error. NO hardcoded system message... except a "You are a helpful assitant.." fallback after keeping the established value precedence of cmd line args then environment then interactively prompts user ... a full argparse section with detailed help and flags plus shortcuts and aliases for lots of options that the program ends up setting/assigning at runtime anyway... Token Counting/ latency time-to-response for strem=off and elapsed time since request + time since first token + time till first token is already printed for streaming along with consolidated chunks which is already printed. Organize the code then order and arrange the methods following conventions... markdown save as also works with context load... planned for future milestone: html out, function calling, tool use: MCP, fastAPI backend mode MCP client/MCP server the '@' mention whihc i have 7 conversations saved with code... and for the end of the road... (sooner then later) this is the _REal_ goal, coming to all apps soon but has to start somewhere: the app _is_ the ide / harness.. this will be the most elementary basic version of this concept... the message history contains a version of the source code, sent to the model with the appropriate context and request and then the app saves the changes as a new worktree - diffs or git patches or both... the app could ask for structured output so the response contains the regular markdown if desired for explaination and documentation (and as a backup if the diffs/patches need subsequent passes - the code with the surrounding context + the diff should make this part II of the app is the ide a multi-componetnt ci/cd agent workflow - the patches are applied, tested and reviewed and finally PR to an feat/integration branch on the main or 2ndary checkout and user 'relaunches to update' git pulls the merged code and theres the next version of the program,, coded by agents/llms during a conversation/request resp. chat-completions messages interaction powered by the version of the same code running that is sent as context along with the request for changes/new feats etc... '' OK i would say there's three Main SPECs there; the agent-software factory: focus on the pr-lifecycle-review and Durable Object issue tracking claims board -- next steps to make this code into something that looks and runs progessionally and finally the 'app is the ide'

</details>
