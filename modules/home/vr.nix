{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home;
in
{
  config = lib.mkIf cfg.vr.enable {
    # WiVRn: OpenXR streaming server for standalone headsets (Quest 3).
    # USB接続時は `adb reverse tcp:9757 tcp:9757` で転送してから
    # ヘッドセット側のWiVRnアプリを起動する（クライアントAPKは
    # https://github.com/WiVRn/WiVRn/releases から対応バージョンを取得）。
    home.packages = [
      pkgs.wivrn
      pkgs.android-tools
    ];

    # active_runtime.json は wivrn-server 自身が管理する（ヘッドセット接続時に
    # 登録し、切断時に解除する）。そのため先にヘッドセットを接続しておくこと
    # （USB時は `adb reverse tcp:9757 tcp:9757`）。
    systemd.user.services.wivrn = {
      Unit = {
        Description = "WiVRn OpenXR streaming server";
        After = [ "network.target" ];
      };
      Service = {
        ExecStart = "${pkgs.wivrn}/bin/wivrn-server";
        Restart = "on-failure";
      };
      Install.WantedBy = [ "default.target" ];
    };

    xdg.configFile."openvr/openvrpaths.vrpath".text = ''
      {
        "config" :
        [
          "~/.local/share/Steam/config"
        ],
        "external_drivers" : null,
        "jsonid" : "vrpathreg",
        "log" :
        [
          "~/.local/share/Steam/logs"
        ],
        "runtime" :
        [
          "${pkgs.opencomposite}/lib/opencomposite"
        ],
        "version" : 1
      }
    '';
  };
}
