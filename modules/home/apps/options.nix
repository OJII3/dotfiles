# Apps module options
# All option definitions for dot.home.apps.*
{ lib, ... }:
{
  options.dot.home.apps = {
    vicinae = {
      enable = lib.mkEnableOption "Vicinae launcher";
    };

    bambuStudio = {
      enable = lib.mkEnableOption "Bambu Studio";
    };

    # Cross-platform (macOS & Linux)
    common = {
      enable = lib.mkEnableOption "Common cross-platform apps (JetBrains Toolbox, Slack, etc.)";
    };

    # Linux-specific
    linux = {
      common = {
        enable = lib.mkEnableOption "Common Linux desktop apps";
      };

      hyprland = {
        enable = lib.mkEnableOption "Hyprland-specific apps";
      };
    };

    # macOS-specific apps
    darwin = {
      enable = lib.mkEnableOption "macOS-specific apps";
    };
  };
}
