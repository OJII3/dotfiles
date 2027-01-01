# Home Manager Desktop modules
# Desktop environment configuration with customizable options.
#
# Options are defined in ./options.nix
# Config implementations are split into separate files for maintainability.
#
{ config, lib, ... }:
let
  cfg = config.dot.home.desktop;
in
{
  imports = [
    ./anyrun
    ./fcitx5
    ./gnome
    ./hyprland
    ./kanata
    ./options.nix
    ./shojiwm
    ./swaync
    ./theme.nix
    ./uwsm
    ./vivaldi
    ./waybar
    ./wlogout
    ./xremap

    # darwin
    ./aerospace
    ./hammerspoon
    ./jankyborders
  ];

  # Base desktop configuration (if needed)
  config = lib.mkIf cfg.enable {
    # Common desktop settings can go here
  };
}
