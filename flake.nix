{
  nixConfig = {
    accept-flake-config = true;
  };

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    nixpkgs-stable.url = "github:NixOS/nixpkgs/nixos-25.11";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixos-unstable";
    nixpkgs-xr.url = "github:nix-community/nixpkgs-xr";
    nixos-hardware.url = "github:NixOS/nixos-hardware/master";
    proxmox-nixos.url = "github:SaumonNet/proxmox-nixos";
    nixos-wsl.url = "github:nix-community/NixOS-WSL/main";
    openlogi = {
      url = "github:AprilNEA/OpenLogi?dir=packaging";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    sops-nix.url = "github:Mic92/sops-nix";
    hyprland.url = "github:hyprwm/Hyprland";
    hyprpolkitagent.url = "github:hyprwm/hyprpolkitagent";
    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-hazkey = {
      url = "github:aster-void/nix-hazkey";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.home-manager.follows = "home-manager";
    };
    # hyprland-plugins = {
    #   url = "github:hyprwm/hyprland-plugins";
    #   inputs.hyprland.follows = "hyprland";
    # };
    nur = {
      url = "github:nix-community/NUR";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-darwin = {
      url = "github:LnL7/nix-darwin/master";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-on-droid = {
      url = "github:nix-community/nix-on-droid/release-24.05";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-homebrew.url = "github:zhaofengli/nix-homebrew";
    brew-nix = {
      url = "github:BatteredBunny/brew-nix";
      inputs.brew-api.follows = "brew-api";
    };
    brew-api = {
      url = "github:BatteredBunny/brew-api";
      flake = false;
    };
    oculus-vr-tap = {
      url = "github:oculus-vr/homebrew-repo";
      flake = false;
    };
    confetti.url = "github:ojii3/confetti";
    anthropics-skills = {
      url = "github:anthropics/skills/main";
      flake = false;
    };
    moonbit-skills = {
      url = "github:moonbitlang/skills/master";
      flake = false;
    };
    wandb-skills = {
      url = "github:wandb/skills/main";
      flake = false;
    };
    remotion-skills = {
      url = "github:remotion-dev/skills/main";
      flake = false;
    };
    llm-agents-nix.url = "github:numtide/llm-agents.nix";
    dsh.url = "github:OJII3/dsh";
    moonbit-overlay = {
      url = "github:moonbit-community/moonbit-overlay";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    shojiwm = {
      url = "github:bea4dev/ShojiWM";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    shoji-bar-4 = {
      url = "github:bea4dev/shoji-bar-4";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    inputs:
    let
      inherit (inputs.nixpkgs) lib;
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      darwinSystems = [
        "aarch64-darwin"
      ];
    in
    {
      nixosConfigurations = (import ./hosts inputs).nixos;
      homeConfigurations = (import ./hosts inputs).home-manager;
      darwinConfigurations = (import ./hosts inputs).nix-darwin;
      nixOnDroidConfigurations = (import ./hosts inputs).nix-on-droid;

      formatter = lib.genAttrs systems (system: inputs.nixpkgs.legacyPackages.${system}.nixfmt-tree);

      checks = lib.genAttrs systems (
        system:
        {
          formatting =
            inputs.nixpkgs.legacyPackages.${system}.runCommand "nix-fmt-check-${system}" { src = ./.; }
              ''
                cp -rL $src src
                chmod -R u+w src
                cd src
                ${inputs.nixpkgs.legacyPackages.${system}.nixfmt-tree}/bin/treefmt --ci --tree-root "$PWD"
                touch $out
              '';
        }
        // lib.optionalAttrs (builtins.elem system darwinSystems) {
          darwin-modules =
            let
              pkgs = inputs.nixpkgs.legacyPackages.${system};
              darwin = inputs.nix-darwin.lib.darwinSystem {
                inherit system;
                modules = [
                  ./modules/darwin
                  inputs.nix-homebrew.darwinModules.nix-homebrew
                  {
                    dot.darwin = {
                      core.enable = true;
                      desktop = {
                        enable = true;
                        apps.enable = true;
                      };
                      networking = {
                        enable = true;
                        cloudflared.enable = true;
                      };
                    };
                    nix.enable = false;
                    system.stateVersion = 6;
                  }
                ];
                specialArgs = {
                  inherit inputs;
                  hostname = "eval-test";
                  username = "eval-test";
                };
              };
            in
            builtins.seq darwin.config.system.build.toplevel.drvPath (
              pkgs.runCommand "darwin-modules" { } ''
                echo "Darwin module evaluation: OK" >&2
                touch $out
              ''
            );
        }
      );
    };
}
