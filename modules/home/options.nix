# Home Manager module options
# All option definitions for dot.home.*
{
  config,
  lib,
  pkgs,
  ...
}:
{
  options.dot.home = {
    # Shell
    zsh = {
      enable = lib.mkEnableOption "Zsh shell configuration";
    };

    # Editor
    neovim = {
      enable = lib.mkEnableOption "Neovim editor";
    };

    # Version control
    git = {
      enable = lib.mkEnableOption "Git configuration";
      signing = {
        format = lib.mkOption {
          type = lib.types.enum [
            "openpgp"
            "ssh"
          ];
          default = "openpgp";
          description = "Git signature format";
        };
        key = lib.mkOption {
          type = lib.types.str;
          default =
            if config.dot.home.git.signing.format == "ssh" then "~/.keys/git-signing" else "37547FAD690A6133";
          description = "Git signing key";
        };
      };
    };

    # GPG
    gpg = {
      enable = lib.mkEnableOption "GPG configuration";
      pinentryPackage = lib.mkOption {
        type = lib.types.enum [
          "tty"
          "qt"
          "gnome3"
          "mac"
        ];
        default = "tty";
        description = "Pinentry package type: tty, qt, or gnome3";
      };
    };

    # Container tools
    podman = {
      enable = lib.mkEnableOption "Podman service";
    };

    # Kopia repository server
    kopia = {
      enable = lib.mkEnableOption "Kopia repository server (user service)";

      package = lib.mkPackageOption pkgs "kopia" { };

      dataDir = lib.mkOption {
        type = lib.types.str;
        default = "${config.home.homeDirectory}/.local/share/kopia";
        description = "Directory holding the Kopia config file (kopia.config) and the repository (repository/).";
      };

      listenAddress = lib.mkOption {
        type = lib.types.str;
        default = "0.0.0.0";
        description = "Address the repository server listens on.";
      };

      port = lib.mkOption {
        type = lib.types.port;
        default = 51515;
        description = "TCP port the repository server listens on.";
      };

      controlUsername = lib.mkOption {
        type = lib.types.str;
        default = "server-control";
        description = "Username of the server control account.";
      };

      ui = lib.mkOption {
        type = lib.types.bool;
        default = false;
        description = "Serve the Kopia HTML UI on the same address.";
      };

      repositoryPasswordFile = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = "File containing the repository password. Required when enabled.";
      };

      serverControlPasswordFile = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = "File containing the server control password. Required when enabled.";
      };
    };

    # Environment
    direnv = {
      enable = lib.mkEnableOption "Direnv integration";
    };

    # Secrets
    sops = {
      enable = lib.mkEnableOption "Sops secrets management";
    };

    # Password manager
    bitwarden = {
      enable = lib.mkEnableOption "Bitwarden password manager";
    };

    # Note-taking
    obsidian = {
      enable = lib.mkEnableOption "Obsidian note-taking app";
      vaultName = lib.mkOption {
        type = lib.types.str;
        default = "OJII3Vault";
        description = "Name of the Obsidian vault";
      };
      vaultPath = lib.mkOption {
        type = lib.types.str;
        default = "Documents/Obsidian/OJII3Vault";
        description = "Path to the Obsidian vault relative to home directory";
      };
    };

    # Network
    network = {
      enable = lib.mkEnableOption "Network utilities";
    };

    cloudflared = {
      enable = lib.mkEnableOption "Cloudflare Tunnel user service";

      tokenFile = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = "File containing the Cloudflare Tunnel token. Required when enabled.";
      };
    };

    kdewallet = {
      enable = lib.mkEnableOption "KDE wallet integration";
    };

    kdeconnect = {
      enable = lib.mkEnableOption "KDE Connect";
    };

    gnomeKeyring = {
      enable = lib.mkEnableOption "GNOME Keyring";
    };

    vr = {
      enable = lib.mkEnableOption "VR support (OpenComposite)";
      wivrn.enable = lib.mkEnableOption "WiVRn OpenXR streaming for Quest";
    };

    # Blender build manager
    blenderLauncher = {
      enable = lib.mkEnableOption "Blender Launcher V2 build manager";
    };

    # Apps
    apps = {
      vicinae = {
        enable = lib.mkEnableOption "Vicinae launcher";
      };
      bambuStudio = {
        enable = lib.mkEnableOption "Bambu Studio";
      };
      # Cross-platform (macOS & Linux)
      common = {
        enable = lib.mkEnableOption "Common cross-platform apps (JetBrains Toolbox, Slack, etc.)";
      };
      # Linux-specific
      linux = {
        common = {
          enable = lib.mkEnableOption "Common Linux desktop apps";
        };
        hyprland = {
          enable = lib.mkEnableOption "Hyprland-specific apps";
        };
        gnome = {
          enable = lib.mkEnableOption "GNOME-specific apps";
        };
      };
      # macOS-specific apps
      darwin = {
        enable = lib.mkEnableOption "macOS-specific apps";
      };
    };
  };
}
