{
  inputs,
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.ai;
  opencode2 = inputs.llm-agents-nix.packages.${pkgs.stdenv.hostPlatform.system}.opencode2;

  # opencode2 内蔵の OTel は内部処理のスパンまで送ってしまうため無効化する。
  # 使用量は usage プラグインが、trace は Langfuse プラグインが送る。
  usageEndpoint = "https://opencode-usage.ojii3-cloudflare-workers-test.workers.dev/ingest";

  # USAGE_TOKEN と Langfuse の鍵は nix store に残さず、起動時に sops の復号済みファイルから読む。
  opencode2Telemetry = pkgs.symlinkJoin {
    name = "opencode2-telemetry";
    paths = [ opencode2 ];
    inherit (opencode2) meta version passthru;
    preferLocalBuild = true;
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      wrapProgram $out/bin/opencode2 \
        --set-default OTEL_SDK_DISABLED "true" \
        --set-default USAGE_ENDPOINT "${usageEndpoint}" \
        --set-default LANGFUSE_BASE_URL "https://jp.cloud.langfuse.com" \
        --run 'export USAGE_TOKEN="$(<${config.sops.secrets.usage_token.path})"' \
        --run 'export LANGFUSE_PUBLIC_KEY="$(<${config.sops.secrets.langfuse_public_key.path})" LANGFUSE_SECRET_KEY="$(<${config.sops.secrets.langfuse_secret_key.path})"'
    '';
  };

  commonPackages =
    with pkgs;
    [
      bun
      uv
      agent-browser
    ]
    ++ lib.lists.optionals (pkgs.stdenv.hostPlatform.isLinux) [
      libnotify
    ];
in
{
  config = lib.mkIf (cfg.enable && cfg.opencode.enable) {
    home.packages = commonPackages;
    programs.opencode = {
      enable = true;
      context = ./AGENTS.md;
      package = if config.dot.home.sops.enable then opencode2Telemetry else opencode2;
    };
    home.file.".config/opencode/opencode.jsonc".source = ./opencode.jsonc;
    home.file.".config/opencode/tui.jsonc".source = ./tui.jsonc;
    home.file.".config/opencode/agents" = {
      source = ./agents;
      recursive = true;
    };
    home.file.".config/opencode/skills/japanese-document-writing" = {
      source = ../skills/japanese-document-writing;
      recursive = true;
    };
    home.file.".config/opencode/skills/prune-comments-and-docs" = {
      source = ../skills/prune-comments-and-docs;
      recursive = true;
    };
    home.file.".config/opencode/plugins/usage.ts".source = ./plugins/usage.ts;
    # pstack の OpenCode プラグイン。opencode.jsonc から ./pstack/opencode を読む。
    home.file.".config/opencode/pstack".source = "${inputs.pstack-claude}/plugins/pstack";
  };
}
