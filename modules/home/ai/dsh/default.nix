{
  config,
  inputs,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.ai;
  service = cfg.dsh.backgroundService;
  dsh = inputs.llm-agents-nix.packages.${pkgs.stdenv.hostPlatform.system}.dsh;
in
{
  config = lib.mkIf (cfg.enable && cfg.dsh.enable) {
    home.packages = [ dsh ];

    systemd.user.services.dsh = lib.mkIf (service.enable && pkgs.stdenv.hostPlatform.isLinux) {
      Unit.Description = "dsh web background service";

      Service = {
        Type = "simple";
        WorkingDirectory = config.home.homeDirectory;
        Environment = [ "SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt" ];
        ExecStart = lib.concatStringsSep " " (
          [
            "${dsh}/bin/dsh"
            "--profile"
            "web"
            "--host"
            service.host
            "--port"
            (toString service.port)
            "--no-open"
          ]
          ++ lib.optionals (service.publicUrl != null) [
            "--public-url"
            (lib.escapeShellArg service.publicUrl)
          ]
          ++ lib.concatMap (host: [
            "--trusted-host"
            (lib.escapeShellArg host)
          ]) service.trustedHosts
        );
        Restart = "on-failure";
        RestartSec = 5;
      };

      Install.WantedBy = [ "default.target" ];
    };
  };
}
