{ config, ... }:
{
  imports = [
    ../../modules/home
  ];

  programs.dsh.enable = true;

  services.dsh = {
    enable = true;
    publicUrl = "https://dsh-himeko.ojii3.dev/";
    trustedHosts = [ "dsh-himeko.ojii3.dev" ];
    secretEnvironment.FIREWORKS_API_KEY = config.sops.secrets.fireworks_api_key.path;
  };

  dot.home = {
    # Shell & Editor
    zsh.enable = true;
    neovim.enable = true;
    git.enable = true;
    gpg = {
      enable = true;
      pinentryPackage = "mac";
    };
    direnv.enable = true;
    sops.enable = true;
    podman.enable = true;

    # Terminal
    terminal = {
      enable = true;
      ghostty.enable = true;
      kitty.enable = false;
    };

    # Development
    dev = {
      enable = true;
      jetbrains.enable = true;
      mise.enable = false;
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
      # opencode.enable = true;
    };

    apps = {
      bambuStudio.enable = true;
      common.enable = true;
      darwin.enable = true;
    };

    gaming.minecraft.enable = true;

    obsidian.enable = true;

    cloudflared = {
      enable = true;
      tokenFile = config.sops.secrets.cloudflare_tunnel_token_himeko.path;
    };

    desktop = {
      hammerspoon.enable = true;
      jankyborders.enable = true;
    };
  };

  programs.zsh.initContent = ''
    export SSH_AUTH_SOCK=$(gpgconf --list-dirs agent-ssh-socket)
  '';

  home.stateVersion = "26.05";
}
