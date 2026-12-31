# Transcript tools

`chatcomp transcript` reads a saved conversation or a standalone answer. Use the shell
when the next step is already known. Use the local MCP server when a model needs to pick
which block to inspect. Both paths use the same parser. Neither executes extracted code.

## Try it offline

The core package handles Markdown, extraction and file output. From a source checkout,
install `python -m pip install -e ".[dev,mcp]"` in your virtual environment to include
Ruff and the stdio server. The examples that use `jq` assume it is on your PATH.

In an empty directory, make a small conversation with two Python blocks and a shell example.

````sh
cat > messages.json <<'JSON'
{"messages":[
  {"role":"user","content":"Double a number."},
  {"role":"assistant","content":"```python\ndef double(x):return x*2\n```\n```sh\npython demo.py\n```"},
  {"role":"assistant","content":[{"type":"text","text":"```python\nprint(double(3))\n```"}]}
]}
JSON
chatcomp transcript markdown messages.json -o readable.md
chatcomp transcript markdown messages.json --style chatcomp -o history.md
chatcomp transcript blocks history.md --role assistant -f list
````

`readable.md` uses role headings and display text. Use `--style chatcomp` for a
round trip with message roles, text parts, tool IDs and other fields preserved.
`history.md` contains three code blocks. Their indices are 1 (Python), 2 (shell)
and 3 (Python). An inventory lists message number, role, language and character count
without printing the source.

```sh
chatcomp transcript blocks history.md --role assistant --lang python
chatcomp transcript blocks history.md --role assistant --index 1 -f first -o double.py
chatcomp transcript blocks history.md --role assistant --lang python -f concat -o demo.py
```

The first command prints two records on separate lines.

```jsonl
{"lang":"python","code":"def double(x):return x*2"}
{"lang":"python","code":"print(double(3))"}
```

`-f json` returns a single array. `-f first` writes one block as text. `-f concat`
requires `--lang` and joins matching blocks in order with a blank line. Only combine
fragments meant to share a file. An answer can contain several independent solutions.
Raw file output ends with a newline. `-o` creates a private file in an existing directory
and refuses existing paths. Ordinary shell redirection follows your shell's overwrite rules.

For a custom step, filter by language and collect the strings into an array before
calling `join`. The second command emits one JSON object suitable for `prepare`.

```sh
chatcomp transcript blocks history.md | jq -rs 'map(select(.lang=="python") | .code) | join("\n\n")'
chatcomp transcript blocks history.md --lang python | jq -s '{lang:"python", code:map(.code) | join("\n\n")}'
```

## Input and selection rules

- Supply a UTF-8 file or pipe data to `markdown` or `blocks`. A missing path or `-` reads
  stdin. Use `--input-format plain|markdown|json|jsonl` to override the extension or stdin
  detection, for example when a standalone answer starts with a Markdown link.
- JSON accepts an array of messages, a `{"messages":[...]}` wrapper, a single message
  or a `chatcomp -f json` answer. JSONL accepts message records and ChatComp journals.
  Replacements take effect and partial responses are excluded. A `partial` marker must
  be a boolean on a message with `ts` and `index`. An invalid journal record stops
  extraction so that a damaged history cannot silently yield partial code.
- ChatComp Markdown is decoded before looking for fences. An ordinary Markdown answer
  such as a `/write` export counts as a single `user` message. Omit `--role` for these
  files. For full histories, use `--role assistant` to exclude examples from prompts.
  If an answer starts with a heading such as `## Example` followed by a `markdown`
  fence, use `--input-format plain` to keep that fence as part of the answer.
- Block and message numbers start at 1 **after** role selection. Language filters
  preserve these indices. Use identical role filters when listing and extracting.
- Fences start on their own line with up to three spaces and at least three backticks
  or tildes. The first info word is lowercased. Missing tags become `text`. A closing
  fence uses the same character and at least the opening length. Shorter runs inside
  are code. Extraction normalizes CRLF to LF and removes the single framing newline.
  Each text part is scanned separately. Images, inline code, blockquotes and deeply
  indented list examples are outside this scanner's scope.
- An unfinished fence stops code extraction. Markdown remains readable. No matches
  produce empty JSONL or `[]`. Raw modes require a match. A usage, input or file error
  returns exit code 2 and diagnostics on stderr.

## Prepare a Python candidate

Use one JSON block per invocation. Python and `py` tags use Ruff from the active Python
environment. Formatting and linting run on stdin with isolated settings and no cache.
An inline `noqa` cannot suppress findings in this check. Other languages can go through
the same `blocks` interface into your chosen formatter.

```sh
chatcomp transcript blocks history.md --role assistant --index 1 | chatcomp transcript prepare
```

`prepared` means local checks passed. The result includes formatted `code`, `lang`
and `diagnostics`. Lint or syntax findings yield `hold` and exit code 1 before a
model request. A hold still contains the code for inspection. Do not pass it along
just because a `code` field exists.

### Optional model review

Only `--review SPEC` sends data to a provider. Set up the intended model and endpoint
using [ChatComp configuration](../README.md#start-a-conversation) or pass
`-m MODEL -u BASE_URL --api-key-env NAME` to `prepare`. The following example can
consume provider credits. It sends the spec and one clean, formatted candidate, with
review instructions and no tools or prior messages.

```sh
printf '%s\n' 'Implement double(x) to return twice x, with no side effects.' > approved.md
set -o pipefail
chatcomp transcript blocks history.md --role assistant --index 1 |
  chatcomp transcript prepare --review approved.md |
  jq -ej 'select(.status == "approved") | .code'
```

The final filter passes only approved code to stdout. A model must return a JSON
object containing `status` (`approved`, `needs_fix` or `reject`) and an `issues` array
whose entries have `severity` and `description`. Approval requires exactly one assistant
text response with `finish_reason: "stop"`, no refusal and no tool or function calls.
Missing completion metadata, interrupted or filtered output, conflicting answers,
malformed JSON, duplicate fields, nonfinite numbers and critical or major findings yield `hold`.
A failed request also yields `hold` and exit code 1, with a brief diagnostic on stderr.
Keep the complete JSON result for a review ledger. An external orchestrator can request
a revision, cap review rounds and decide what happens next. This command never applies
a patch, opens a PR or changes the model's inference settings.

## Local stdio server

Launch the server through the client. It reads the selected file once and reserves
stdin and stdout for MCP. Its tools cannot choose another input file. Restart it to
read a newer snapshot. This example uses your configured chat provider, which receives
the tool definitions and any results the model requests.

```sh
chatcomp --mcp-stdio 'chatcomp transcript serve history.md --role assistant --max-chars 2048' \
  --allow-tool list_code_blocks --allow-tool extract_code \
  -p 'List the Python blocks, then read just the first one. Explain what it returns.'
```

For another MCP client, set the command to the absolute path of the virtual environment's
`chatcomp` executable and the arguments to `["transcript","serve","/absolute/path/history.md","--role","assistant"]`.

| Tool | Input | Result |
| --- | --- | --- |
| `list_code_blocks` | Optional `lang` and `offset` | Up to 16 entries with stable indices and sizes |
| `extract_code` | One `index` or one `lang` | A page of one block or the joined language group |
| `history_to_markdown` | Optional `style` | A page of readable or ChatComp Markdown |
| `prepare_python` | One `index`, requires `--ruff` | A formatted page, local status and up to ten findings |
| `save_code` | `filename` and either `index` or `lang` | Complete original code selection with final newline |
| `save_markdown` | `filename` and optional `style` | Complete Markdown export |

The MCP response carries data once in `structuredContent` with a short text summary.
For more results, pass `next_offset` back as `offset` with the same selection.
Offsets start at zero. The default page is 4,096 characters for code and Markdown.
Pages accumulate in the conversation context. Use `list_code_blocks` first to
choose the sections that fit your model's token budget.

Save tools appear only with `--output-dir EXISTING_DIRECTORY`. Choose a dedicated
artifact directory outside any import or startup path. The tools accept simple base
filenames and refuse overwrites. Omit `--allow-tool` for writes in interactive chat
to keep the confirmation prompt. Saving code does not approve it. Keep the release
decision in the review step.
