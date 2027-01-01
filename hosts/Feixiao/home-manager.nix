{ config, ... }:
{
  imports = [
    ../../modules/home
  ];

  programs.dsh.enable = true;

  services.dsh = {
    enable = true;
    publicUrl = "https://dsh-feixiao.ojii3.dev/";
    trustedHosts = [ "dsh-feixiao.ojii3.dev" ];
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

    # Desktop
    desktop = {
      enable = true;
      fcitx5.enable = true;
      kanata.enable = true;
      theme.enable = true;
      vivaldi.enable = false;
    };

    # Terminal
    terminal = {
      enable = true;
      ghostty.enable = true;
    };

    # Development
    dev = {
      enable = true;
      jetbrains.enable = false;
      mise.enable = false;
      zellij.enable = false;
    };

    ai = {
      enable = true;
      claude.enable = false;
      codex.enable = true;
      chatgpt.enable = true;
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
        };
      };
    };

    # Apps
    apps.linux.common.enable = true;

    # Other
    bitwarden.enable = true;
    network.enable = true;
    cloudflared = {
      enable = true;
      tokenFile = config.sops.secrets.cloudflare_tunnel_token_feixiao.path;
    };
  };

  targets.genericLinux = {
    enable = true;
    gpu = {
      enable = true;
    };
  };

  programs.zsh.initContent = ''
    [ -f /opt/ros/humble/setup.zsh ] && source /opt/ros/humble/setup.zsh
  '';

  home.stateVersion = "26.05";
}
