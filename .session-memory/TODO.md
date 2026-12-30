# Outstanding work

- [ ] Before [#8](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/8)
  merges, decide which supporting files belong in a public repository. Preserve private
  originals outside Git and separately assess prior published copies.
- [ ] Cover CLI review diagnostics and incomplete provider responses with fresh-process
  loopback tests before relying on the optional approval step in #8.
- [ ] Get a maintainer decision on [MessageHistory.__add__](../src/chatcomp/history.py)
  before changing its behavior. It currently mutates the left operand. The alternative
  in [M0](../TODO.md) reserves mutation for `__iadd__`.

See the [roadmap](../ROADMAP.md) and [project TODO](../TODO.md) for the full M3+ backlog.
