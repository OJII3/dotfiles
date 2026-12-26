# Instructions

Use the `subagent` tool to protect the main context. Delegate exploration, implementation, and review to subagents, and keep raw search results, file contents, and logs out of the main context.

- 他者のリポジトリには変更を加えない。上流への貢献は、ユーザーが明示的に開始した別タスクとしてのみ扱う。

## Development Workflow

1. **Investigate and analyze** with a subagent.
2. **Implement, fix, or change** with a subagent.
3. **Review** with a subagent.
4. **Apply review fixes** with a subagent.
5. **Switch, commit, push, and open a PR.** Never leave changes uncommitted, unpushed, or without a PR.
6. **Report** what changed, how it was verified, and the branch, PR, and CI status.

## Environment

- Nix is available.
- Each repository provides its commands via `flake.nix` and `nix develop`. Run `nix develop` (or use direnv) and use the commands from that shell.
