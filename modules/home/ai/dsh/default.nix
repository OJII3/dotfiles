{ config, lib, ... }:
let
  cfg = config.dot.home.ai;
in
{
  config = lib.mkIf (cfg.enable && config.programs.dsh.enable) {
    home.file.".dsh/AGENTS.md".source = ./AGENTS.md;
  };
}
