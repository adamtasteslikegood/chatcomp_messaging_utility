# Reporting a security issue

Keep vulnerabilities, exploit details and credentials out of public issues, discussions and pull requests.

1. Check [Security advisories](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/security/advisories) for **Report a vulnerability**. Use that private form when available.
2. If the form is unavailable, ask the maintainer in [Discussions](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/discussions) for a private reporting channel. Post only the request for a channel. Wait for a private route before sharing any details.

In private, include the affected commit or version, impact, operating system, Python version and minimal steps using synthetic data. Mention whether the issue reproduces on current `main` if you checked.

## Protect your data

Revoke exposed provider keys at the provider and replace them locally. Avoid attaching `.env`, `.chatcomp/`, logs, exports or raw `--show-config` output. Configuration can include private prompts and paths. Conversation journals retain earlier turns after undo and clear. Only connect trusted MCP servers and review tool arguments before approval.
