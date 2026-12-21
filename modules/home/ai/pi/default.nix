{
  inputs,
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.ai;
  pi = inputs.llm-agents-nix.packages.${pkgs.stdenv.hostPlatform.system}.pi;

  # Langfuse プラグイン用の鍵は nix store に残さず、起動時に sops の復号済みファイルから読む。
  piTelemetry = pkgs.symlinkJoin {
    name = "pi-telemetry";
    paths = [ pi ];
    inherit (pi) meta version passthru;
    preferLocalBuild = true;
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      wrapProgram $out/bin/pi \
        --set-default LANGFUSE_BASE_URL "https://jp.cloud.langfuse.com" \
        --run 'export LANGFUSE_PUBLIC_KEY="$(<${config.sops.secrets.langfuse_public_key.path})" LANGFUSE_SECRET_KEY="$(<${config.sops.secrets.langfuse_secret_key.path})"'
    '';
  };
in
{
  config = lib.mkIf (cfg.enable && cfg.pi.enable) {
    home.packages = [
      (if config.dot.home.sops.enable then piTelemetry else pi)
    ];

    home.file.".pi/agent/AGENTS.md".source = ./AGENTS.md;
    home.file.".pi/agent/models.json".source = ./models.json;

    home.activation.piSettingsGenerate = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      settingsPath="${config.home.homeDirectory}/.pi/agent/settings.json"
      mkdir -p "$(dirname "$settingsPath")"
      temporarySettings="$(mktemp "''${settingsPath}.tmp.XXXXXX")"
      trap 'rm -f "$temporarySettings"' EXIT
      if [[ -f "$settingsPath" ]]; then
        ${pkgs.jq}/bin/jq --slurpfile seed ${./settings.json} '
          (.packages // []) as $existingPackages
          | . * $seed[0]
          | .packages = (
              ($existingPackages + ($seed[0].packages // []))
              | reduce .[] as $package ([]; if index($package) then . else . + [$package] end)
            )
        ' "$settingsPath" > "$temporarySettings"
      else
        cp ${./settings.json} "$temporarySettings"
      fi
      chmod 600 "$temporarySettings"
      mv -f "$temporarySettings" "$settingsPath"
    '';
  };
}
