# Home Manager Modules

## 概要

Home Manager 用のモジュール。`dot.home.*` 名前空間でオプションベースの設定を提供。

## ディレクトリ構成

```
modules/home/
├── default.nix      # エントリポイント
├── options.nix      # dot.home.* オプション定義
├── desktop/
│   ├── default.nix  # desktop エントリポイント
│   ├── options.nix  # dot.home.desktop.* オプション定義
│   ├── theme.nix
│   └── */           # anyrun, fcitx5, gnome, hyprland, kanata, shojiwm, swaync, uwsm, vivaldi, waybar, wlogout, xremap
│                    # darwin 専用: aerospace, hammerspoon, jankyborders
├── terminal/
│   ├── default.nix
│   ├── options.nix
│   └── */           # ghostty, kitty, wezterm
├── ai/
│   ├── default.nix
│   ├── options.nix
│   ├── onshape-mcp.nix
│   ├── skills.nix
│   ├── skills/      # 内蔵スキル (各 */SKILL.md)
│   └── */           # antigravity, chatgpt, claude, codex, dsh, herdr, opencode, orca, pi, t3code
├── dev/
│   ├── default.nix
│   ├── options.nix
│   ├── mise.nix
│   └── */           # jetbrains, vscode, zellij
├── apps/
│   ├── default.nix
│   ├── options.nix  # dot.home.apps.* オプション定義
│   ├── common.nix   # クロスプラットフォームアプリ (macOS & Linux)
│   ├── darwin.nix   # macOS 専用アプリ
│   ├── bambu-studio.nix
│   ├── vicinae.nix
│   └── linux/       # Linux 専用アプリ (common.nix, hyprland.nix)
├── gaming/
│   ├── default.nix
│   ├── options.nix
│   └── minecraft.nix
├── zsh/             # Zsh 設定 (default.nix, scripts/)
├── neovim/          # Neovim 設定 (default.nix, nvim/, yamllint/)
├── git/             # Git 設定 (default.nix, .tigrc)
└── *.nix            # ルートレベルモジュール (bitwarden, blender-launcher, cloudflared, direnv, gnome-keyring, gpg, kdeconnect, kdewallet, kopia, network, obsidian, podman, sops, vr)
```

## 使い方

ホストの `home-manager.nix` で `dot.home.*` オプションを設定:

```nix
{ ... }:
{
  imports = [
    ../../modules/home
  ];

  dot.home = {
    # Shell & Editor
    zsh.enable = true;
    neovim.enable = true;
    git.enable = true;
    gpg = {
      enable = true;
      pinentryPackage = "gnome3";  # "tty", "qt", "gnome3", "mac"
    };
    direnv.enable = true;
    sops.enable = true;

    # Desktop
    desktop = {
      enable = true;
      hyprland.enable = true;  # or gnome.enable = true;
      waybar.enable = true;
      anyrun.enable = true;
      swaync.enable = true;
      wlogout.enable = true;
      fcitx5.enable = true;
      theme.enable = true;
      vivaldi.enable = true;
      # macOS 専用
      # aerospace.enable = true;
      # jankyborders.enable = true;
      # hammerspoon.enable = true;
    };

    # Terminal
    terminal = {
      enable = true;
      ghostty.enable = true;
      # kitty.enable = true;
    };

    # Development
    dev = {
      enable = true;
      vscode.enable = true;
      jetbrains.enable = true;
      mise.enable = true;
      zellij.enable = true;
    };

    # AI
    ai = {
      enable = true;
      claude.enable = true;
      codex.enable = true;
      chatgpt.enable = true;
      opencode.enable = true;
      antigravity.enable = true;
      pi.enable = true;
      t3code = {
        enable = true;
        backgroundService.enable = true;
      };
    };

    # Apps
    apps = {
      common.enable = true;    # クロスプラットフォームアプリ (JetBrains Toolbox, Slack 等)
      linux = {
        common.enable = true;    # 一般的な Linux デスクトップアプリ
        hyprland.enable = true;  # Hyprland 専用アプリ
      };
      darwin.enable = true;      # macOS 専用アプリ
    };

    # Other
    bitwarden.enable = true;
    network.enable = true;
    kdewallet.enable = true;
    kdeconnect.enable = true;
    gnomeKeyring.enable = true;
    vr.enable = true;
  };
}
```

## 利用可能なオプション

### ルートレベル (`dot.home.*`)

| オプション | 説明 |
|-----------|------|
| `zsh.enable` | Zsh シェル設定 |
| `neovim.enable` | Neovim エディタ |
| `git.enable` | Git 設定 |
| `git.signing.format` | Git 署名形式: `"openpgp"`, `"ssh"` (default `"openpgp"`) |
| `git.signing.key` | Git 署名鍵 |
| `gpg.enable` | GPG 設定 |
| `gpg.pinentryPackage` | Pinentry タイプ: `"tty"`, `"qt"`, `"gnome3"`, `"mac"` |
| `podman.enable` | Podman サービス |
| `kopia.enable` | Kopia リポジトリサーバー (ユーザーサービス) |
| `kopia.package` | Kopia パッケージ |
| `kopia.dataDir` | 設定ファイルとリポジトリを置くディレクトリ |
| `kopia.listenAddress` | 待ち受けアドレス (default `"0.0.0.0"`) |
| `kopia.port` | 待ち受けポート (default `51515`) |
| `kopia.controlUsername` | サーバー制御アカウントのユーザー名 (default `"server-control"`) |
| `kopia.ui` | 同じアドレスで Kopia HTML UI を配信する (default `false`) |
| `kopia.repositoryPasswordFile` | リポジトリパスワードを含むファイル (有効時は必須) |
| `kopia.serverControlPasswordFile` | サーバー制御パスワードを含むファイル (有効時は必須) |
| `direnv.enable` | Direnv 統合 |
| `sops.enable` | Sops シークレット管理 |
| `bitwarden.enable` | Bitwarden パスワードマネージャー |
| `obsidian.enable` | Obsidian ノートアプリ |
| `obsidian.vaultName` | Obsidian vault の名前 (default `"OJII3Vault"`) |
| `obsidian.vaultPath` | ホームディレクトリからの vault のパス |
| `network.enable` | ネットワークユーティリティ |
| `cloudflared.enable` | Cloudflare Tunnel ユーザーサービス |
| `cloudflared.tokenFile` | Cloudflare Tunnel トークンファイル (sops-nix の復号済みパスなど) |
| `kdewallet.enable` | KDE wallet 統合 |
| `kdeconnect.enable` | KDE Connect |
| `gnomeKeyring.enable` | GNOME Keyring |
| `vr.enable` | VR サポート (OpenComposite) |
| `vr.wivrn.enable` | WiVRn と ADB。サーバーと同じ版の GitHub 版 WiVRn を Quest に入れて接続する（Blender は Vulkan バックエンドで起動）。 |
| `blenderLauncher.enable` | Blender Launcher V2 ビルドマネージャー |

#### Kopia リポジトリサーバー (`dot.home.kopia`)

Home Manager の systemd ユーザーサービスとして動かす。データは既定で
`~/.local/share/kopia`、パスワードは sops の `secrets/kopia.yaml` から
起動時に読む。ログインセッションから独立させるには NixOS 側の
`users.users.<user>.linger = true` が必要。Cipher では Cloudflare WARP
インターフェースの 51515/tcp のみ開放し、TLS は終端しない前提。

### Apps (`dot.home.apps.*`)

| オプション | 説明 |
|-----------|------|
| `vicinae.enable` | Vicinae ランチャー |
| `bambuStudio.enable` | Bambu Studio (Linux / macOS) |
| `common.enable` | クロスプラットフォームアプリ (JetBrains Toolbox, Slack, Postman 等) |
| `linux.common.enable` | 一般的な Linux デスクトップアプリ (Discord, Blender, VLC 等) |
| `linux.hyprland.enable` | Hyprland 専用アプリ (Nautilus, Evince 等) |
| `darwin.enable` | macOS 専用アプリ (brew casks) |

### Desktop (`dot.home.desktop.*`)

| オプション | 説明 |
|-----------|------|
| `enable` | デスクトップ環境 (ベース) |
| `hyprland.enable` | Hyprland コンポジター (hyprpaper, hyprlock を有効化。hypridle は設定ファイルのみ配置) |
| `shojiwm.enable` | ShojiWM コンポジターと shoji-bar-4 (Linux) |
| `gnome.enable` | GNOME デスクトップ |
| `power.serverLike` | GNOME ユーザー設定で蓋閉じ動作とアイドル時スリープを無効化。NixOS 側でも `dot.desktop.power.serverLike` を有効化 |
| `waybar.enable` | Waybar ステータスバー |
| `anyrun.enable` | Anyrun ランチャー |
| `swaync.enable` | SwayNC 通知センター |
| `wlogout.enable` | Wlogout ログアウトメニュー |
| `fcitx5.enable` | Fcitx5 入力メソッド |
| `kanata.enable` | Kanata キーリマッピング (Linux) |
| `xremap.enable` | Xremap キーリマッピング |
| `hammerspoon.enable` | Hammerspoon (CapsLock tap=Esc/hold=Ctrl, macOS) |
| `theme.enable` | デスクトップテーマ |
| `vivaldi.enable` | Vivaldi ブラウザ |
| `aerospace.enable` | Aerospace ウィンドウマネージャー (macOS) |
| `jankyborders.enable` | JankyBorders ウィンドウボーダー (macOS) |

### Terminal (`dot.home.terminal.*`)

| オプション | 説明 |
|-----------|------|
| `enable` | ターミナル (ベース: フォント等) |
| `ghostty.enable` | Ghostty ターミナル |
| `kitty.enable` | Kitty ターミナル |
| `wezterm.enable` | WezTerm ターミナル |

### Dev (`dot.home.dev.*`)

| オプション | 説明 |
|-----------|------|
| `enable` | 開発ツール (ベース: ユーティリティ) |
| `vscode.enable` | VS Code |
| `jetbrains.enable` | JetBrains IDE 設定 |
| `mise.enable` | mise バージョンマネージャー |
| `zellij.enable` | Zellij ターミナルマルチプレクサー |

### Gaming (`dot.home.gaming.*`)

| オプション | 説明 |
|-----------|------|
| `minecraft.enable` | Prism Launcher による Minecraft |

### AI (`dot.home.ai.*`)

| オプション | 説明 |
|-----------|------|
| `enable` | AI アシスタント共通設定 |
| `claude.enable` | Claude Code |
| `codex.enable` | Codex |
| `chatgpt.enable` | ChatGPT Desktop |
| `opencode.enable` | OpenCode |
| `orca.enable` | Orca (agentic development environment, GUI + CLI) |
| `orca.backgroundService.enable` | Orca ヘッドレスランタイムを systemd ユーザーサービスとして実行 |
| `orca.backgroundService.bind` | ランタイムの待ち受けアドレス (default `0.0.0.0`) |
| `orca.backgroundService.port` | ランタイムの待ち受けポート (default `6768`) |
| `orca.backgroundService.pairingAddress` | ペアリングリンクに書き込むクライアント向けエンドポイント |
| `antigravity.enable` | Antigravity |
| `antigravity.remoteControl.enable` | Antigravity Remote Control daemon |
| `pi.enable` | Pi コーディングエージェント |
| `t3code.enable` | T3 Code CLI and desktop app |
| `t3code.backgroundService.enable` | T3 Code background service |
| `t3code.backgroundService.host` | Background service bind address (default `0.0.0.0`) |

`herdr` は `ai.enable` で、`onshape-mcp` は `ai.enable` と `sops.enable` で有効になります（個別オプションはありません）。

`orca.backgroundService.enable` は `orca serve` を Home Manager の systemd ユーザーサービスとして常駐させます。`bind` と `port` で待ち受け先を指定し、`pairingAddress` はペアリングリンクに載せるクライアント向けのアドレスです。Cipher では Cloudflare WARP インターフェースの `ws://100.96.0.14:6768` を設定します。`pairingAddress` が未指定の場合は Orca が既定の LAN アドレスを選びます。`backgroundService` を有効にすると、アクティベーション時に `ghq list --full-path` のリポジトリを Orca へ登録し、同じ処理を `orca-import-ghq` コマンドとして導入します。

T3 Code は `llm-agents.nix` から CLI とデスクトップアプリを導入します。`t3code.backgroundService.enable` は macOS で LaunchAgent、Linux で systemd ユーザーサービスを作ります。サービスはデスクトップ内蔵サーバーと状態を共有しないよう `~/.t3-service` を使い、標準では `0.0.0.0:3773` で待ち受けます。Cipher では Cloudflare WARP インターフェースからの接続用に `3773/tcp` を許可します。サービス側の接続設定では `T3CODE_HOME="$HOME/.t3-service" t3 connect` を使ってください。起動サービスは Home Manager が管理するため、CLI 側のバックグラウンドサービス登録は選ばないでください。

`antigravity.remoteControl.enable` は `agy remote-control serve` を macOS で LaunchAgent、Linux で systemd ユーザーサービスとして常駐させます。各ホストで初回サインインが必要です（`agy login` 等）。認証トークンは agy 自身が管理し、ファイルまたは macOS Keychain に保存されるため sops では管理しません。agy を更新した後はサービスを再起動して反映します（Linux: `systemctl --user restart antigravity-cli-daemon`、macOS: `launchctl kickstart -k gui/$(id -u)/com.google.antigravity-cli-daemon`）。ログは Linux では `journalctl --user -u antigravity-cli-daemon`、macOS では `~/Library/Logs/antigravity-cli-daemon.log` と `~/Library/Logs/antigravity-cli-daemon-error.log` で確認できます。起動サービスは Home Manager が管理するため、自前の unit を生成する `agy remote-control start`/`stop` は使わないでください。Remote Control daemon は shared local CLI server も兼ねるため `agy server stop`/`restart` も避けます。ログインセッションから独立させる linger は NixOS 管理ホスト（Aglaea, Bronya, Cyrene, Cipher）で `users.users.ojii3.linger = true` を設定済みです。Ubuntu などの generic Linux ホスト（Evanescia, Feixiao, March7th）では `sudo loginctl enable-linger ojii3` を一度実行してください。

dsh は `llm-agents.nix` の dsh パッケージを利用し、home-manager モジュールはこのリポジトリの `modules/home/ai/dsh/module.nix` で定義しています。`programs.dsh.enable` で CLI を、`services.dsh.enable` で `dsh --profile web` を常駐させます。Linux では systemd ユーザーサービス、macOS では LaunchAgent として起動します。標準では `127.0.0.1:3080` で待ち受け、起動トークンを含む URL は Linux では `journalctl --user -u dsh`、macOS では `~/Library/Logs/dsh.log` で確認してください。Cipher、Feixiao、March7th、Himeko では Cloudflare Tunnel 経由で公開し、`services.dsh.publicUrl` と `services.dsh.trustedHosts` にそれぞれの公開ホスト名を設定します。`services.dsh.secretEnvironment` には sops の secret ファイルを渡せ、例えば `services.dsh.secretEnvironment.FIREWORKS_API_KEY = config.sops.secrets.fireworks_api_key.path;` とするとサービス起動時に `FIREWORKS_API_KEY` が環境変数として読み込まれます。`programs.dsh.enable` が有効な場合、`modules/home/ai/dsh/AGENTS.md` をユーザー共通の指示として `~/.dsh/AGENTS.md` に配置します。

`cloudflared.enable` は sops-nix のトークンファイルを使って Cloudflare Tunnel を Linux では systemd ユーザーサービス、macOS では LaunchAgent として常駐させます。リモート管理トンネルの Public Hostname は Zero Trust ダッシュボードで `http://127.0.0.1:3080` に転送し、Access ポリシーで保護してください。トークンは `sops secrets/secrets.json` で更新します。
