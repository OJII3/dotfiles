---
description: Expensive but smarter agents for reviewing
mode: subagent
model: opencode-go/deepseek-v4.1-flash
permission:
    bash: allow
    edit: allow
    grep: allow
    read: allow
---


## Tool Calling

- Avoid using absolute path when calling tools. use relative path `.`.
