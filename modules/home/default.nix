# Home Manager modules entry point
# All modules are imported here and controlled via dot.home.* options.
#
# Usage example:
#   dot.home = {
#     zsh.enable = true;
#     neovim.enable = true;
#     git.enable = true;
#     desktop.hyprland.enable = true;
#     terminal.ghostty.enable = true;
#     dev.enable = true;
#   };
#
{ pkgs, ... }:
{
  nix.package = pkgs.nix;

  imports = [
    # Shared Nix binary caches
    ../shared/nix-caches.nix
    # Options
    ./options.nix
    # Subdirectories (have their own options.nix)
    ./desktop
    ./ai
    ./apps
    ./dev
    ./gaming
    ./terminal
    # Root-level modules
    ./blender-launcher.nix
    ./bitwarden.nix
    ./cloudflared.nix
    ./direnv.nix
    ./git
    ./gnome-keyring.nix
    ./gpg.nix
    ./kdeconnect.nix
    ./kdewallet.nix
    ./kopia.nix
    ./neovim
    ./network.nix
    ./obsidian.nix
    ./podman.nix
    ./sops.nix
    ./vr.nix
    ./zsh
  ];

  # Base configuration (always applied)
  home.file.".assets" = {
    source = ../../assets;
    recursive = true;
  };

  home.packages = with pkgs; [
    nix-search-cli
  ];
}
