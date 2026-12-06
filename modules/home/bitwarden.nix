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
  config = lib.mkIf cfg.bitwarden.enable {
    home.packages = with pkgs; [
      bitwarden-desktop
    ];

    # Bitwarden 2026.6+ は既定で memfd_secret を使うため、実行中はカーネルの
    # secretmem_active() が真になり、システム全体でハイバネーションが無効化される
    # (/sys/power/disk が [disabled]、logind は suspend にフォールバックする)。
    # mlock に切り替えて、ハイバネーションを再び使えるようにする。
    systemd.user.sessionVariables.SECURE_KEY_CONTAINER_BACKEND = "mlock";
  };
}
