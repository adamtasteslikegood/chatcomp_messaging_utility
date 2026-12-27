# Outstanding work

- [ ] Confirm [PR #3](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/3)
  has landed before merging the session memory changes into main.
- [ ] Get a maintainer decision on [MessageHistory.__add__](../src/chatcomp/history.py)
  before changing its behavior. It currently mutates the left operand. The alternative
  in [M0](../TODO.md) reserves mutation for `__iadd__`.

See the [roadmap](../ROADMAP.md) and [project TODO](../TODO.md) for the full M3+ backlog.
