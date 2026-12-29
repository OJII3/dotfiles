{
  config,
  inputs,
  pkgs,
  ...
}:
{
  imports = [
    ../../modules/home
  ];

  home.packages = [
    inputs.shojiwm.packages.${pkgs.stdenv.hostPlatform.system}.default
    inputs.shoji-bar-4.packages.${pkgs.stdenv.hostPlatform.system}.default
    # 既定の ShojiWM 設定が参照するコマンド
    pkgs.kitty
    pkgs.kdePackages.dolphin
    pkgs.playerctl
    pkgs.cliphist
    pkgs.wl-clipboard
    pkgs.grim
    pkgs.slurp
    pkgs.swappy
    pkgs.qt6Packages.qt6ct
    pkgs.bibata-cursors
  ];

  nixpkgs.config = {
    allowUnfree = true;
    nvidia.acceptLicense = true;
  };

  programs.dsh.enable = true;

  services.dsh = {
    enable = true;
    publicUrl = "https://dsh-march7th.ojii3.dev/";
    trustedHosts = [ "dsh-march7th.ojii3.dev" ];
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
      pinentryPackage = "gnome3";
    };
    direnv.enable = true;
    sops.enable = true;

    # Desktop
    desktop = {
      enable = true;
      fcitx5.enable = true;
      kanata.enable = true;
      theme.enable = true;
      browser.vivaldi.enable = false;
    };

    # Terminal
    terminal = {
      enable = true;
      ghostty.enable = true;
    };

    # Development
    dev = {
      enable = true;
      jetbrains.enable = true;
      mise.enable = false;
      zellij.enable = true;
    };

    ai = {
      enable = true;
      codex.enable = true;
      chatgpt.enable = true;
      agy.enable = true;
      agy.remoteControl.enable = true;
      opencode.enable = true;
      pi.enable = true;
      t3code = {
        enable = true;
        backgroundService = {
          enable = true;
        };
      };
    };

    # Apps
    apps.vicinae.enable = true;
    apps.linux.common.enable = true;

    # Other
    bitwarden.enable = true;
    network.enable = true;
    cloudflared = {
      enable = true;
      tokenFile = config.sops.secrets.cloudflare_tunnel_token_march7th.path;
    };
    obsidian.enable = true;
  };

  targets.genericLinux = {
    enable = true;
    gpu = {
      enable = true;
      nvidia = {
        enable = true;
        # Must match the NVIDIA driver version installed on Ubuntu.
        version = "595.112.07";
        sha256 = "sha256-Gjjs1Tii2mIypzMBhAY69Z6fyUbJCMylVb0HkJhIufA=";
      };
    };
  };

  programs.zsh.initContent = ''
    [ -f /opt/ros/humble/setup.zsh ] && source /opt/ros/humble/setup.zsh
  '';

  home.stateVersion = "26.05";
}
