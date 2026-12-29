

Use this `jq` command. It accepts the same message-history shape:

- top-level array: `[{...}, {...}]`
- or object wrapper: `{"messages": [...]}`
- `content` can be a string or an array of text parts
- emits **one JSON object per fenced code block**:

```json
{"lang":"python","code":"print(1)"}
{"lang":"bash","code":"ls -la"}
```

```bash
jq -c '
  def msgs:
    if type == "array" then .
    elif type == "object" and has("messages") then .messages
    else []
    end;

  def texts:
    if type == "string" then .
    elif type == "array" then [ .[] | (.text? // empty) | strings ][]
    else . | tostring
    end;

  def blocks:
    . as $s
    | [ $s
        | gsub("\r\n"; "\n")
        | split("```")
        | to_entries[]
        | select(.key % 2 == 1)
        | .value
        | split("\n") as $lines
        | ($lines | length) as $n
        | ( if ($n > 1 and ($lines[$n - 1] | test("^[[:space:]]*$")))
              then $lines[1:$n - 1]
              else $lines[1:]
            end ) as $code_lines
        | {
            lang: ($lines[0]
                   | sub("^[[:space:]]+"; "")
                   | sub("[[:space:]]+$"; "")),
            code: ($code_lines | join("\n") | rtrimstr("\n"))
          }
        | .lang = (if .lang == "" then "text" else .lang end)
      ];

  msgs
  | .[]
  | .content? // empty
  | texts
  | blocks[]
' "openai.chatcompletionsMessageHistory .json"
```

## Pipe to a file

If you want the first extracted code block written to a file:

```bash
jq -c '
  ... same command as above ...
' "openai.chatcompletionsMessageHistory .json" \
  | jq -r -s '([.[] | .code] | .[0] // empty)' \
  > code.txt
```

If you want only the first `python` block:

```bash
jq -c '
  ... same command as above ...
' "openai.chatcompletionsMessageHistory .json" \
  | jq -r -s '([.[] | select(.lang == "python") | .code] | .[0] // empty)' \
  > code.py
```

If you want all `python` blocks concatenated:

```bash
jq -c '
  ... same command as above ...
' "openai.chatcompletionsMessageHistory .json" \
  | jq -r -s '(.[] | select(.lang == "python") | .code) | join("\n\n")' \
  > all_python.py
```

If you want all blocks as a JSON array instead of NDJSON:

```bash
jq -c '
  ... same command as above ...
' "openai.chatcompletionsMessageHistory .json" \
  | jq -s '.' \
  > blocks.json
```

## Notes

- No language after the backticks becomes:

```json
{"lang":"text","code":"..."}
```

If you want empty instead:

```jq
| .lang = (if .lang == "" then "" else .lang end)
```

- It removes one trailing newline from extracted code, which is usually better for writing files.
- It normalizes `CRLF` to `LF` before extraction.
- It assumes standard triple-backtick fenced code blocks.