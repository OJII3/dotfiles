# Core base configuration: user account, Nix settings.
{ config, lib, ... }:
let
  cfg = config.dot.core;
in
{
  config = lib.mkIf cfg.enable {
    # User account
    users.users.${cfg.user.name} = {
      isNormalUser = true;
      description = cfg.user.name;
      shell = cfg.user.shell;
      extraGroups = cfg.user.extraGroups;
    };

    # Allow unfree packages
    nixpkgs.config.allowUnfree = true;

    # Nix settings
    nix = {
      settings = {
        auto-optimise-store = true;
        experimental-features = [
          "nix-command"
          "flakes"
        ];
        extra-substituters = [
          "https://ros.cachix.org"
          "https://attic-march7th.ojii3.dev/dsh"
        ];
        extra-trusted-public-keys = [
          "ros.cachix.org-1:dSyZxI8geDCJrwgvCOHDoAfOm5sV1wCPjBkKL+38Rvo="
          "dsh:jtVNNzZh0VZhkSoY8z5Ad6dIP7177dOwNWgc7HY8LDw="
        ];
        trusted-users = [
          "root"
        ];
      };
      gc = {
        automatic = true;
        dates = "weekly";
        options = "--delete-older-than 7d";
      };
    };
  };
}
