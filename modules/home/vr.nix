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
  config = lib.mkIf (cfg.vr.enable || cfg.vr.wivrn.enable) {
    assertions = [
      {
        assertion = !(cfg.vr.enable && cfg.vr.wivrn.enable);
        message = "WiVRn manages openvrpaths.vrpath and conflicts with OpenComposite.";
      }
    ];
    home.packages = lib.optionals cfg.vr.wivrn.enable [
      pkgs.wivrn
      pkgs.android-tools
      (pkgs.writeShellScriptBin "blender-vr" ''
        set -eu
        adb -d reverse tcp:9757 tcp:9757
        adb -d shell am start -a android.intent.action.VIEW -d wivrn+tcp://localhost org.meumeu.wivrn.github
        # WiVRn rejects Blender's Wayland OpenGL binding.
        if command -v gamemoderun >/dev/null 2>&1; then
          exec gamemoderun blender --gpu-backend vulkan "$@"
        fi
        exec blender --gpu-backend vulkan "$@"
      '')
    ];

    xdg.configFile."wivrn/config.json" = lib.mkIf cfg.vr.wivrn.enable {
      text = builtins.toJSON {
        bit-depth = 8;
        encoder = {
          encoder = "vaapi";
          codec = "h265";
          options = {
            rc_mode = "CBR";
          };
        };
      };
    };

    systemd.user.services.wivrn = lib.mkIf cfg.vr.wivrn.enable {
      Unit = {
        Description = "WiVRn OpenXR streaming server";
        After = [ "network.target" ];
      };
      Service = {
        ExecStart = "${pkgs.wivrn}/bin/wivrn-server";
        LimitRTPRIO = 95;
        Nice = -10;
        Restart = "on-failure";
      };
      Install.WantedBy = [ "default.target" ];
    };

    xdg.configFile."openvr/openvrpaths.vrpath" = lib.mkIf cfg.vr.enable {
      text = ''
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
  };
}
