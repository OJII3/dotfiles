# Home Manager AI modules
# AI assistant configuration with customizable options.
#
# Options are defined in ./options.nix
#
{
  pkgs,
  config,
  lib,
  inputs,
  ...
}:
let
  cfg = config.dot.home.ai;
in
{
  imports = [
    inputs.dsh.homeManagerModules.default
    ./antigravity
    ./chatgpt
    ./claude
    ./codex
    ./dsh
    ./herdr
    ./onshape-mcp.nix
    ./opencode
    ./options.nix
    ./orca
    ./pi
    ./skills.nix
    ./t3code
  ];

  config = lib.mkIf cfg.enable {

    home.packages =
      with pkgs;
      [
        gomi
        python3Packages.pyyaml
        bun
        uv
      ]
      ++ lib.lists.optionals (pkgs.stdenv.hostPlatform.isDarwin) [
        terminal-notifier
      ]
      ++ lib.lists.optionals (pkgs.stdenv.hostPlatform.isLinux) [
        libnotify
      ];

    programs.zsh.shellAliases = {
      "rm" = "gomi";
    };
  };
}
