# 研究室 Slack の新着を1時間おきに見て、要るものだけ Discord に要約して投稿する。
#
# slack-watch.py は Slack の Web セッション（ブラウザの xoxc トークン + xoxd
# クッキー）で公開/プライベートチャンネル・グループDM・DM を読み、Klein の
# .env にある DISCORD_BOT_TOKEN / OPENCODE_API_KEY で要約と投稿を行う。
# 認証情報はスクリプトに埋め込まず、実行時に読み出す。
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.dot.home.ai.slackWatch;
  script = ./slack-watch.py;
  run = pkgs.writeShellScript "slack-watch-run" ''
    exec ${pkgs.python3}/bin/python3 ${script} run
  '';
in
{
  config = lib.mkIf (cfg.enable && config.dot.home.ai.enable) {
    home.file.".local/bin/slack-watch" = {
      source = script;
      executable = true;
    };

    systemd.user.services.slack-watch = {
      Unit.Description = "Check the lab Slack for new messages and report to Discord";
      Service = {
        Type = "oneshot";
        ExecStart = "${run}";
        Nice = 10;
      };
    };

    systemd.user.timers.slack-watch = {
      Unit.Description = "Hourly lab Slack check";
      Timer = {
        OnCalendar = "*:05";
        RandomizedDelaySec = 45;
        AccuracySec = "1min";
        Persistent = false;
      };
      Install.WantedBy = [ "timers.target" ];
    };
  };
}
