{
  config,
  inputs,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.desktop.shojiwm;
  system = pkgs.stdenv.hostPlatform.system;
in
{
  config = lib.mkIf (cfg.enable && pkgs.stdenv.hostPlatform.isLinux) {
    home.packages = [
      inputs.shojiwm.packages.${system}.default
      inputs.shoji-bar-4.packages.${system}.default
      # 既定の ShojiWM 設定 (packages/config/src/index.tsx) が参照するコマンド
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
  };
}
