# AI Skills

Home Manager で各 AI ツールのスキルディレクトリに配置する Agent Skills。

## 仕組み

`modules/home/ai/skills.nix` がスキルのリンクを管理する。

- **内蔵スキル**: このディレクトリ配下の `*/SKILL.md` を自動検出して登録する。
- **リモートスキル**: `skills.nix` の `remoteSkills` に flake input から定義する。
- **エージェント別の有効化**: 各エージェントフォルダの `skills.nix` (例: `codex/skills.nix`) に有効にするスキルを明示的に列挙する。ここに無いスキルは登録されていても配置されない。ツール間で共有する既定値は無い。
- **enable 連動**: `dot.home.ai.<tool>.enable` が有効なツールにのみリンクする。
- **対象ツール**: `claude` / `codex` / `antigravity` / `pi` / `opencode`。

外部のリポジトリから取り込んだ skill は、出典確認と作者へのリスペクトのため、この README に参照元を残す。

## Sources

| Skill | Source | Notes |
|-------|--------|-------|
| `missing-tools` | [ryoppippi/dotfiles `agents/skills/missing-tools/SKILL.md`](https://github.com/ryoppippi/dotfiles/blob/31766ba36dd3d7cbad1deb7270f5ba0e56e06e2d/agents/skills/missing-tools/SKILL.md) | Missing CLI tools をグローバルインストールせず、`direnv` / comma / `nix run` / `nix shell` で解決する workflow。 |
| `latex-to-typst` | [christopherkenny/skills `skills/latex-to-typst`](https://github.com/christopherkenny/skills/tree/main/skills/latex-to-typst) | LaTeX (.tex) を Typst (.typ) へ変換するリファレンス集。MIT (LICENSE 同梱)。[brycewang-stanford/Auto-Empirical-Research-Skills](https://github.com/brycewang-stanford/Auto-Empirical-Research-Skills) 経由で入手。 |
| `stack-diagram` | [caru-ini/stack-diagram `skills/stack-diagram`](https://github.com/caru-ini/stack-diagram/tree/main/skills/stack-diagram) | 技術スタックから公式ロゴ入りのアーキテクチャ図 (HTML / PNG / TSX) を生成する skill。MIT (LICENSE 同梱)、同梱フォントは SIL OFL 1.1。 |
| `security-audit` | [cloudflare/security-audit-skill `skills/security-audit`](https://github.com/cloudflare/security-audit-skill/tree/main/skills/security-audit) | ソース起点のセキュリティ監査 / ペネトレーションレビュー workflow。攻撃クラス別の companion と `findings.json` の検証スクリプトを同梱。MIT (LICENSE 同梱)。 |
| `moonbit-*`, `ocaml2moonbit-migration` | [moonbitlang/skills](https://github.com/moonbitlang/skills) | MoonBit 公式の Agent Skills 集 (7 個)。`skills.nix` の `remoteSkills` で flake input `moonbit-skills` から参照する。 |
| `wandb-*`, `weave-instrument`, `agentlens-tracing-instrument` | [wandb/skills](https://github.com/wandb/skills) | Weights & Biases 公式の Agent Skills 集 (5 個)。W&B Models / Weave / Launch / EvalTable の操作と計装を扱う。Apache-2.0。 |
| `remotion-best-practices` | [remotion-dev/skills](https://github.com/remotion-dev/skills) | Remotion 公式の Agent Skills。`remotion-best-practices` は create / markup / render / studio / maps / captions / saas など全サブスキルの REFERENCE を内包する router で、単体で全機能を参照できる。 |
