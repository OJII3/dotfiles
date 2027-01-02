# Cloudflare Tunnel user service
# Runs cloudflared with a remotely managed tunnel token from sops-nix.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home;
in
{
  config = lib.mkIf cfg.cloudflared.enable {
    assertions = [
      {
        assertion = cfg.cloudflared.tokenFile != null;
        message = "dot.home.cloudflared.tokenFile must be set.";
      }
    ];

    home.packages = [ pkgs.cloudflared ];

    systemd.user.services.cloudflared = lib.mkIf pkgs.stdenv.hostPlatform.isLinux {
      Unit = {
        Description = "Cloudflare Tunnel";
        Wants = [ "sops-nix.service" ];
        After = [ "sops-nix.service" ];
      };

      Service = {
        Type = "simple";
        ExecStart = "${pkgs.cloudflared}/bin/cloudflared tunnel --no-autoupdate run --token-file ${lib.escapeShellArg cfg.cloudflared.tokenFile}";
        Restart = "on-failure";
        RestartSec = 5;
      };

      Install.WantedBy = [ "default.target" ];
    };

    launchd.agents.cloudflared = lib.mkIf pkgs.stdenv.hostPlatform.isDarwin {
      enable = true;
      config = {
        Label = "com.ojii3.cloudflared.service";
        ProgramArguments = [
          "${pkgs.cloudflared}/bin/cloudflared"
          "tunnel"
          "--no-autoupdate"
          "run"
          "--token-file"
          (toString cfg.cloudflared.tokenFile)
        ];
        RunAtLoad = true;
        KeepAlive = {
          SuccessfulExit = false;
        };
        ProcessType = "Background";
        StandardOutPath = "${config.home.homeDirectory}/Library/Logs/cloudflared.log";
        StandardErrorPath = "${config.home.homeDirectory}/Library/Logs/cloudflared-error.log";
      };
    };
  };
}
