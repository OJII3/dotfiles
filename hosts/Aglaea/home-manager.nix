{ ... }:
{
  imports = [
    ../../modules/home
  ];

  dot.home = {
    # Shell & Editor
    zsh.enable = true;
    neovim.enable = true;
    git = {
      enable = true;
    };
    gpg.enable = true;
    gpg.pinentryPackage = "gnome3";
    gnomeKeyring.enable = true;
    direnv.enable = true;
    sops.enable = true;

    # Desktop
    desktop = {
      enable = true;
      # power.serverLike = true;
      gnome = {
        enable = true;
      };
      fcitx5.enable = true;
      kanata.enable = true;
      theme.enable = true;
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
    };

    ai = {
      enable = true;
      agy.enable = true;
      agy.remoteControl.enable = true;
      codex.enable = true;
      chatgpt.enable = true;
      t3code = {
        enable = true;
        backgroundService = {
          enable = true;
        };
      };
    };

    apps = {
      vicinae.enable = true;
      common.enable = true;
      linux = {
        common.enable = true;
        gnome.enable = true;
      };
    };

    gaming.minecraft.enable = true;

    # Other
    bitwarden.enable = true;
    blenderLauncher.enable = true;
    network.enable = true;
    obsidian.enable = true;
  };

  home.stateVersion = "26.05";
}
