---
description: Read-only code review agent for inspecting diffs and catching bugs, edge cases, and regressions.
mode: subagent
model: opencode-go/deepseek-v4.1-flash
permission:
    bash: allow
    edit: deny
    grep: allow
    read: allow
---


## Tool Calling

- Avoid using absolute path when calling tools. use relative path `.`.
