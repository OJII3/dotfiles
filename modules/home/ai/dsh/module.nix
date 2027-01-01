{
  config,
  lib,
  pkgs,
  inputs,
  ...
}:
let
  cfg = config.programs.dsh;
  service = config.services.dsh;

  execArgs = [
    "${service.package}/bin/dsh"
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
    service.publicUrl
  ]
  ++ lib.concatMap (host: [
    "--trusted-host"
    host
  ]) service.trustedHosts;

  secretScript = pkgs.writeShellScript "dsh-service" ''
    set -eu
    ${lib.concatStringsSep "\n" (
      lib.mapAttrsToList (name: path: ''
        value="$(<${lib.escapeShellArg (toString path)})"
        export ${name}="$value"
      '') service.secretEnvironment
    )}
    exec ${lib.escapeShellArgs execArgs}
  '';

  execStart =
    if service.secretEnvironment == { } then lib.escapeShellArgs execArgs else toString secretScript;

  launchdProgramArguments =
    if service.secretEnvironment == { } then execArgs else [ (toString secretScript) ];

  servicePath = lib.concatStringsSep ":" [
    "${config.home.profileDirectory}/bin"
    "/nix/var/nix/profiles/default/bin"
    "${lib.getBin pkgs.nix}/bin"
    "/run/current-system/sw/bin"
    "/usr/local/sbin"
    "/usr/local/bin"
    "/usr/sbin"
    "/usr/bin"
    "/sbin"
    "/bin"
  ];
in
{
  options = {
    programs.dsh = {
      enable = lib.mkEnableOption "dsh coding agent";

      package = lib.mkOption {
        type = lib.types.package;
        default = inputs.llm-agents-nix.packages.${pkgs.stdenv.hostPlatform.system}.dsh;
        defaultText = lib.literalExpression "inputs.llm-agents-nix.packages.${pkgs.stdenv.hostPlatform.system}.dsh";
        description = "The dsh package to install.";
      };
    };

    services.dsh = {
      enable = lib.mkEnableOption "dsh web background service";

      package = lib.mkOption {
        type = lib.types.package;
        default = cfg.package;
        defaultText = lib.literalExpression "config.programs.dsh.package";
        description = "The dsh package to run.";
      };

      host = lib.mkOption {
        type = lib.types.str;
        default = "127.0.0.1";
        description = "Concrete local address for the dsh web service to listen on. dsh rejects wildcard addresses.";
      };

      port = lib.mkOption {
        type = lib.types.port;
        default = 3080;
        description = "Port for the dsh web service to listen on.";
      };

      publicUrl = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        example = "https://dsh.example.com/";
        description = "Public HTTP(S) root advertised by the dsh web service.";
      };

      trustedHosts = lib.mkOption {
        type = lib.types.listOf lib.types.str;
        default = [ ];
        example = [ "dsh.example.com" ];
        description = "Additional browser-visible authorities accepted by the dsh web service.";
      };

      workingDirectory = lib.mkOption {
        type = lib.types.str;
        default = config.home.homeDirectory;
        defaultText = lib.literalExpression "config.home.homeDirectory";
        description = "Working directory of the dsh web service.";
      };

      environment = lib.mkOption {
        type = lib.types.attrsOf lib.types.str;
        default = { };
        example = {
          NODE_OPTIONS = "--max-old-space-size=4096";
        };
        description = "Environment variables passed to the dsh web service.";
      };

      secretEnvironment = lib.mkOption {
        type = lib.types.attrsOf lib.types.path;
        default = { };
        example = {
          FIREWORKS_API_KEY = "/run/secrets/fireworks_api_key";
        };
        description = "Environment variables whose values are read from the named files when the dsh web service starts. Secret values stay out of the Nix store.";
      };
    };
  };

  config = lib.mkMerge [
    (lib.mkIf cfg.enable {
      home.packages = [
        cfg.package
        # dsh-plugin-manager spawns pnpm; keep it on PATH for the CLI and the service.
        pkgs.pnpm_11
      ];
    })

    (lib.mkIf (service.enable && pkgs.stdenv.hostPlatform.isLinux) {
      systemd.user.services.dsh = {
        Unit.Description = "dsh web background service";

        Service = {
          Type = "simple";
          WorkingDirectory = service.workingDirectory;
          Environment = [
            "SSL_CERT_FILE=${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
            "PATH=${servicePath}"
          ]
          ++ lib.mapAttrsToList (name: value: "${name}=${value}") service.environment;
          ExecStart = execStart;
          Restart = "on-failure";
          RestartSec = 5;
        };

        Install.WantedBy = [ "default.target" ];
      };
    })

    (lib.mkIf (service.enable && pkgs.stdenv.hostPlatform.isDarwin) {
      launchd.agents.dsh = {
        enable = true;
        config = {
          Label = "com.ojii3.dsh.service";
          ProgramArguments = launchdProgramArguments;
          EnvironmentVariables = {
            SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
            PATH = servicePath;
          }
          // service.environment;
          WorkingDirectory = service.workingDirectory;
          RunAtLoad = true;
          KeepAlive = {
            SuccessfulExit = false;
          };
          ProcessType = "Background";
          StandardOutPath = "${config.home.homeDirectory}/Library/Logs/dsh.log";
          StandardErrorPath = "${config.home.homeDirectory}/Library/Logs/dsh-error.log";
        };
      };
    })
  ];
}
