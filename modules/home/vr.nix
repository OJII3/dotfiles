{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home;
  blenderVrOptimizePy = pkgs.writeText "blender-vr-optimize.py" ''
    import bpy
    from bpy.app.handlers import persistent

    _saved = None

    def _capture(scene, wm):
        ee = scene.eevee
        sh = wm.xr_session_settings.shading
        return {
            "scene": scene,
            "use_fast_gi": ee.use_fast_gi,
            "use_taa_reprojection": ee.use_taa_reprojection,
            "taa_samples": ee.taa_samples,
            "use_shadows": ee.use_shadows,
            "xr_shading_type": sh.type,
        }

    def _apply_vr_fast(scene, wm):
        ee = scene.eevee
        sh = wm.xr_session_settings.shading
        ee.use_fast_gi = False
        ee.use_taa_reprojection = False
        ee.taa_samples = 1
        ee.use_shadows = False
        if sh.type == "RENDERED":
            sh.type = "MATERIAL"

    def _restore(wm):
        global _saved
        if _saved is None:
            return
        scene = _saved["scene"]
        try:
            ee = scene.eevee
            ee.use_fast_gi = _saved["use_fast_gi"]
            ee.use_taa_reprojection = _saved["use_taa_reprojection"]
            ee.taa_samples = _saved["taa_samples"]
            ee.use_shadows = _saved["use_shadows"]
            wm.xr_session_settings.shading.type = _saved["xr_shading_type"]
        except ReferenceError:
            pass
        _saved = None

    def _poll_xr():
        global _saved
        ctx = bpy.context
        wm = ctx.window_manager
        running = bpy.types.XrSessionState.is_running(ctx)
        if running and _saved is None:
            _saved = _capture(ctx.scene, wm)
            _apply_vr_fast(ctx.scene, wm)
        elif not running and _saved is not None:
            _restore(wm)
        return 0.5

    @persistent
    def _on_save_pre(_dummy):
        if _saved is not None:
            _restore(bpy.context.window_manager)

    @persistent
    def _on_save_post(_dummy):
        global _saved
        ctx = bpy.context
        if bpy.types.XrSessionState.is_running(ctx) and _saved is None:
            _saved = _capture(ctx.scene, ctx.window_manager)
            _apply_vr_fast(ctx.scene, ctx.window_manager)

    @persistent
    def _on_load_post(_dummy):
        global _saved
        _saved = None
        if not bpy.app.timers.is_registered(_poll_xr):
            bpy.app.timers.register(_poll_xr, first_interval=0.5, persistent=True)

    bpy.app.handlers.save_pre.append(_on_save_pre)
    bpy.app.handlers.save_post.append(_on_save_post)
    bpy.app.handlers.load_post.append(_on_load_post)
    bpy.app.timers.register(_poll_xr, first_interval=0.5, persistent=True)
  '';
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
          exec gamemoderun blender --gpu-backend vulkan "$@" --python ${blenderVrOptimizePy}
        fi
        exec blender --gpu-backend vulkan "$@" --python ${blenderVrOptimizePy}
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
