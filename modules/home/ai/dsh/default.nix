{ config, lib, ... }:
let
  cfg = config.dot.home.ai;
in
{
  imports = [ ./module.nix ];

  config = lib.mkIf (cfg.enable && config.programs.dsh.enable) {
    home.file.".dsh/AGENTS.md".source = ./AGENTS.md;
  };
}
