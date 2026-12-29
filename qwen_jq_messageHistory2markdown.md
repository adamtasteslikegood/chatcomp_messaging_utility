

Use this `jq` command. It handles either:

- a JSON array of messages: `[{"role":"user",...}, ...]`
- or an object wrapping the messages: `{"messages":[...]}`

```bash
jq -r '
  (if type == "array" then .
   elif type == "object" and has("messages") then .messages
   else []
   end)
  | map(
      "## \((.role // "unknown")
             | if . == "user" then "User"
               elif . == "assistant" then "Assistant"
               elif . == "system" then "System"
               else .
               end)"
      + (if (.content? | type) == "string" then "\n\n\t" + .content else "" end)
    )
  | join("\n\n")
' openai.chatcompletionsMessageHistory.json
```

If your actual filename has a space, like `openai.chatcompletionsMessageHistory .json`, quote it:

```bash
jq -r '
  (if type == "array" then .
   elif type == "object" and has("messages") then .messages
   else []
   end)
  | map(
      "## \((.role // "unknown")
             | if . == "user" then "User"
               elif . == "assistant" then "Assistant"
               elif . == "system" then "System"
               else .
               end)"
      + (if (.content? | type) == "string" then "\n\n\t" + .content else "" end)
    )
  | join("\n\n")
' "openai.chatcompletionsMessageHistory .json"
```

Example output:

```md
## User

	What is the capital of France?

## Assistant

	The capital of France is Paris.
```

If you want the heading to use the raw `role` value exactly, like `## user` instead of `## User`, replace this part:

```jq
((.role // "unknown")
 | if . == "user" then "User"
   elif . == "assistant" then "Assistant"
   elif . == "system" then "System"
   else .
   end)
```

with just:

```jq
(.role // "unknown")
```

So the command becomes:

```bash
jq -r '
  (if type == "array" then .
   elif type == "object" and has("messages") then .messages
   else []
   end)
  | map(
      "## \(.role // "unknown")"
      + (if (.content? | type) == "string" then "\n\n\t" + .content else "" end)
    )
  | join("\n\n")
' openai.chatcompletionsMessageHistory.json
```

If you also want non-string `content` values included, for example JSON arrays, use this version:

```bash
jq -r '
  (if type == "array" then .
   elif type == "object" and has("messages") then .messages
   else []
   end)
  | map(
      "## \((.role // "unknown")
             | if . == "user" then "User"
               elif . == "assistant" then "Assistant"
               elif . == "system" then "System"
               else .
               end)"
      + (
          if (.content? | type) == "string" then "\n\n\t" + .content
          elif .content? == null then ""
          else "\n\n\t" + (.content | tojson)
          end
        )
    )
  | join("\n\n")
' openai.chatcompletionsMessageHistory.json
```