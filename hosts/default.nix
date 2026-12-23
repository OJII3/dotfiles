inputs:
let
  mkNixosSystem =
    {
      system,
      hostname,
      username,
      modules,
    }:
    inputs.nixpkgs.lib.nixosSystem {
      inherit system modules;
      specialArgs = {
        inherit inputs hostname username;
      };
    };

  mkHomeManagerConfiguration =
    {
      system,
      username,
      overlays,
      modules,
    }:
    inputs.home-manager.lib.homeManagerConfiguration {
      pkgs = import inputs.nixpkgs {
        inherit system;
        overlays = [ inputs.dsh.overlays.default ] ++ overlays;
        config = {
          allowUnfree = true;
          # fcitx5-gtk の gtk2-immodule.cache が gtk2 (broken 扱い) を参照するため、
          # gtk2 が削除される NixOS 27.05 までは警告に留める。
          problems.handlers."gtk+".broken = "warn";
        };
      };
      extraSpecialArgs = {
        inherit inputs username;
        pkgs-stable = import inputs.nixpkgs-stable {
          inherit system overlays;
          config = {
            allowUnfree = true;
            problems.handlers."gtk+".broken = "warn";
          };
        };
      };
      modules = modules ++ [
        {
          home = {
            inherit username;
            homeDirectory = "${if system == "aarch64-darwin" then "/Users" else "/home"}/${username}";
          };
          programs.home-manager.enable = true;
        }
      ];
    };

  mkDarwinSystem =
    {
      system,
      hostname,
      username,
      modules,
    }:
    inputs.nix-darwin.lib.darwinSystem {
      inherit system;
      modules = modules ++ [
        {
          nix.enable = false;
          # stateVersion = "6";
        }
        # inputs.nur.modules.darwin.default
        inputs.nix-homebrew.darwinModules.nix-homebrew
      ];
      pkgs = import inputs.nixpkgs {
        inherit system;
        config = {
          allowUnfree = true;
        };
      };
      specialArgs = {
        inherit inputs hostname username;
      };
    };

  mkNixOnDroidConfiguration =
    { system, modules }:
    inputs.nix-on-droid.lib.nixOnDroidConfiguration {
      pkgs = import inputs.nixpkgs {
        inherit system;
        config = {
          allowUnfree = true;
        };
      };
      inherit modules;
    };
in
{
  # NixOS ========================================================================
  nixos = {
    Aglaea = mkNixosSystem {
      system = "x86_64-linux";
      hostname = "Aglaea";
      username = "ojii3";
      modules = [
        ./Aglaea/nixos.nix
        inputs.openlogi.nixosModules.default
        inputs.nixpkgs-xr.nixosModules.nixpkgs-xr
      ];
    };
    Bronya = mkNixosSystem {
      system = "x86_64-linux";
      hostname = "Bronya";
      username = "ojii3";
      modules = [
        ./Bronya/nixos.nix
        inputs.nixpkgs-xr.nixosModules.nixpkgs-xr
      ];
    };
    Cyrene = mkNixosSystem {
      system = "x86_64-linux";
      hostname = "Cyrene";
      username = "ojii3";
      modules = [
        inputs.nixos-wsl.nixosModules.default
        ./Cyrene/nixos-wsl.nix
      ];
    };
    Cipher = mkNixosSystem {
      system = "x86_64-linux";
      hostname = "Cipher";
      username = "ojii3";
      modules = [
        ./Cipher/nixos.nix
      ];
    };
  };

  # Home Manager ====================================================================
  home-manager = {
    "ojii3@Aglaea" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [
        ./Aglaea/home-manager.nix
      ];
    };
    "ojii3@Bronya" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Bronya/home-manager.nix ];
    };
    "ojii3@Cyrene" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Cyrene/home-manager.nix ];
    };
    "ojii3@Feixiao" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Feixiao/home-manager.nix ];
    };
    "ojii3@Evanescia" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Evanescia/home-manager.nix ];
    };
    "ojii3@March7th" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./March7th/home-manager.nix ];
    };
    "ojii3@Lingsha" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Lingsha/home-manager.nix ];
    };
    "ojii3@Cipher" = mkHomeManagerConfiguration {
      system = "x86_64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Cipher/home-manager.nix ];
    };
    "ojii3@Himeko" = mkHomeManagerConfiguration {
      system = "aarch64-darwin";
      username = "ojii3";
      overlays = [
        inputs.brew-nix.overlays.default
        (final: prev: {
          direnv = prev.direnv.overrideAttrs (old: {
            doCheck = false;
          });
        })
      ];
      modules = [
        ./Himeko/home-manager.nix
      ];
    };
    "ojii3@Welt" = mkHomeManagerConfiguration {
      system = "aarch64-linux";
      username = "ojii3";
      overlays = [ ];
      modules = [ ./Welt/home-manager.nix ];
    };
  };

  # MacOS ==========================================================================
  nix-darwin = {
    "Himeko" = mkDarwinSystem {
      system = "aarch64-darwin";
      hostname = "Himeko";
      username = "ojii3";
      modules = [
        ./Himeko/darwin.nix
      ];
    };
  };

  nix-on-droid = {
    "SilverWolf" = mkNixOnDroidConfiguration {
      system = "aarch64-linux";
      modules = [ ./SilverWolf/nix-on-droid.nix ];
    };
  };
}
