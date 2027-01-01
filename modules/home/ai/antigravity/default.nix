{
  inputs,
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.ai;
  settingsFile = ./settings.json;
  generateSettingsScript = ./generate_settings.sh;
  settingsPath = "${config.home.homeDirectory}/.gemini/antigravity-cli/settings.json";
  system = pkgs.stdenv.hostPlatform.system;
  isLinux = pkgs.stdenv.hostPlatform.isLinux;
  isDarwin = pkgs.stdenv.hostPlatform.isDarwin;
  agy = inputs.llm-agents-nix.packages.${system}.antigravity-cli;
  commonPackages =
    with pkgs;
    [
      gomi
      bun
      uv
    ]
    ++ lib.lists.optionals (pkgs.stdenv.hostPlatform.isDarwin) [
      terminal-notifier
    ]
    ++ lib.lists.optionals (pkgs.stdenv.hostPlatform.isLinux) [
      libnotify
    ];
in
{
  config = lib.mkIf (cfg.enable && cfg.antigravity.enable) {
    home.packages = commonPackages ++ [
      agy
    ];

    home.file.".gemini/AGENTS.md".source = ./AGENTS.md;
    home.file.".gemini/config/mcp_config.json".source = ./mcp_config.json;

    home.activation.antigravitySettingsGenerate = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      PATH="${pkgs.ghq}/bin:${pkgs.git}/bin:${pkgs.jq}/bin:$PATH" \
        ${pkgs.bash}/bin/bash ${generateSettingsScript} \
        '${settingsFile}' \
        '${settingsPath}'
    '';

    systemd.user.services.antigravity-cli-daemon =
      lib.mkIf (cfg.antigravity.remoteControl.enable && isLinux)
        {
          Unit = {
            Description = "agy remote-control daemon";
            After = [ "network.target" ];
            StartLimitIntervalSec = 0;
          };
          Service = {
            Type = "simple";
            ExecStart = "${agy}/bin/agy remote-control serve";
            Restart = "on-failure";
            RestartSec = 10;
            RestartPreventExitStatus = 3;
            TimeoutStopSec = 30;
            Environment = [ "AGY_CLI_DISABLE_AUTO_UPDATE=true" ];
          };
          Install.WantedBy = [ "default.target" ];
        };

    launchd.agents.antigravity-cli-daemon =
      lib.mkIf (cfg.antigravity.remoteControl.enable && isDarwin)
        {
          enable = true;
          config = {
            Label = "com.google.antigravity-cli-daemon";
            ProgramArguments = [
              "${agy}/bin/agy"
              "remote-control"
              "serve"
            ];
            EnvironmentVariables.AGY_CLI_DISABLE_AUTO_UPDATE = "true";
            WorkingDirectory = config.home.homeDirectory;
            RunAtLoad = true;
            KeepAlive = {
              SuccessfulExit = false;
            };
            ProcessType = "Background";
            StandardOutPath = "${config.home.homeDirectory}/Library/Logs/antigravity-cli-daemon.log";
            StandardErrorPath = "${config.home.homeDirectory}/Library/Logs/antigravity-cli-daemon-error.log";
          };
        };
  };
}
