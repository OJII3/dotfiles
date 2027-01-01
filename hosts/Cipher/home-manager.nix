{ config, pkgs, ... }:
{
  home.packages = with pkgs; [
    noto-fonts-cjk-sans
    noto-fonts-cjk-serif
  ];

  imports = [
    ../../modules/home
  ];

  programs.dsh.enable = true;

  services.dsh = {
    enable = true;
    publicUrl = "https://dsh-cipher.ojii3.dev/";
    trustedHosts = [ "dsh-cipher.ojii3.dev" ];
    secretEnvironment.FIREWORKS_API_KEY = config.sops.secrets.fireworks_api_key.path;
  };

  dot.home = {
    # Shell & Editor
    zsh.enable = true;
    neovim.enable = true;
    git = {
      enable = true;
      signing = {
        format = "ssh";
      };
    };
    gpg = {
      enable = true;
      pinentryPackage = "tty";
    };
    direnv.enable = true;
    sops.enable = true;

    # Kopia repository server
    kopia = {
      enable = true;
      repositoryPasswordFile = config.sops.secrets.kopia_repository_password.path;
      serverControlPasswordFile = config.sops.secrets.kopia_server_control_password.path;
    };

    # Terminal
    terminal = {
      enable = false;
    };

    # Development
    dev = {
      enable = true;
      mise.enable = false;
      zellij.enable = false;
    };

    ai = {
      enable = true;
      claude.enable = false;
      codex.enable = true;
      antigravity.enable = true;
      antigravity.remoteControl.enable = true;
      opencode.enable = true;
      pi.enable = true;
      t3code = {
        enable = true;
        backgroundService = {
          enable = true;
        };
      };
      orca = {
        enable = false;
        backgroundService = {
          enable = true;
          pairingAddress = "ws://100.96.0.14:6768";
        };
      };
    };

    apps.linux.common.enable = true;

    # Other
    network.enable = true;
    cloudflared = {
      enable = true;
      tokenFile = config.sops.secrets.cloudflare_tunnel_token_cipher.path;
    };
    gnomeKeyring.enable = false;
    kdeconnect.enable = false;
  };

  targets.genericLinux = {
    enable = true;
    gpu = {
      enable = false;
    };
  };

  home.stateVersion = "26.05";
}
