{
  config,
  inputs,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.desktop;
in
{
  imports = [ inputs.nix-hazkey.homeModules.hazkey ];

  config = lib.mkIf cfg.fcitx5.enable {
    services.hazkey.enable = true;

    # ShojiWM は graphical-session.target を起動しないため、ユーザーマネージャー
    # 起動時（default.target）に起動し、セッション終了に連動して停止しないよう上書きする。
    systemd.user.services.hazkey-server = {
      Unit.PartOf = lib.mkForce [ ];
      Install.WantedBy = lib.mkForce [ "default.target" ];
    };

    i18n.inputMethod = {
      enable = true;
      type = "fcitx5";
      fcitx5.waylandFrontend = true;
      fcitx5.addons = with pkgs; [
        fcitx5-mozc
        fcitx5-gtk
        fcitx5-skk
      ];
    };

    home.packages = with pkgs; [
      skkDictionaries.l
      skktools
    ];

    home.file.".config/libskk" = {
      source = ./config/libskk;
      recursive = true;
    };
  };
}
