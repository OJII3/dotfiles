# Agent Skills のリンク管理
#
# 「skills/<name>/SKILL.md」形式で発見されるスキルを、有効化されたツールの
# スキルディレクトリへ symlink する。
#
# 有効化は各エージェントフォルダの skills.nix に明示的に列挙したものだけ。
# 自動で全ツールへ配る既定値は持たない。
{
  inputs,
  lib,
  config,
  ...
}:
let
  cfg = config.dot.home.ai;
  inherit (lib)
    filterAttrs
    attrNames
    listToAttrs
    filter
    concatMap
    optionals
    mkMerge
    ;

  # ツール → スキル配置ディレクトリ
  skillDirs = {
    claude = ".claude/skills";
    codex = ".codex/skills";
    agy = ".gemini/config/skills";
    pi = ".pi/agent/skills";
    opencode = ".config/opencode/skills";
  };

  # 各エージェントフォルダの skills.nix に有効スキルの完全なリストを置く。
  # ここに無いスキルは、定義や ./skills/<name> が存在しても配置されない。
  enabledSkills = lib.genAttrs (attrNames skillDirs) (tool: import (./. + "/${tool}/skills.nix"));

  # ディレクトリ直下のサブディレクトリ名一覧
  subdirsOf = dir: attrNames (filterAttrs (_: type: type == "directory") (builtins.readDir dir));

  # 内蔵スキル(./skills/<name>/)
  localSkillsDir = ./skills;
  localSkills = optionals (builtins.pathExists localSkillsDir) (
    map (name: {
      inherit name;
      src = localSkillsDir + "/${name}";
    }) (subdirsOf localSkillsDir)
  );

  # 単体リモートスキル
  remoteSkills = [
    {
      name = "pdf";
      src = inputs.anthropics-skills;
      baseDir = "skills/pdf";
    }
    {
      name = "webapp-testing";
      src = inputs.anthropics-skills;
      baseDir = "skills/webapp-testing";
    }
    {
      name = "frontend-design";
      src = inputs.anthropics-skills;
      baseDir = "skills/frontend-design";
    }
    {
      name = "mcp-builder";
      src = inputs.anthropics-skills;
      baseDir = "skills/mcp-builder";
    }
    {
      name = "pptx";
      src = inputs.anthropics-skills;
      baseDir = "skills/pptx";
    }
    {
      name = "docx";
      src = inputs.anthropics-skills;
      baseDir = "skills/docx";
    }
    {
      name = "doc-coauthoring";
      src = inputs.anthropics-skills;
      baseDir = "skills/doc-coauthoring";
    }
    {
      name = "xlsx";
      src = inputs.anthropics-skills;
      baseDir = "skills/xlsx";
    }
  ]
  ++
    map
      (name: {
        inherit name;
        src = inputs.moonbit-skills;
        baseDir = "skills/${name}";
      })
      [
        "moonbit-agent-guide"
        "moonbit-c-binding"
        "moonbit-orientation"
        "moonbit-proof"
        "moonbit-refactoring"
        "moonbit-spec-test-development"
        "ocaml2moonbit-migration"
      ]
  ++
    map
      (name: {
        inherit name;
        src = inputs.wandb-skills;
        baseDir = "skills/${name}";
      })
      [
        "agentlens-tracing-instrument"
        "wandb-autoresearch"
        "wandb-eval-tables"
        "wandb-primary"
        "weave-instrument"
      ]
  ++ [
    {
      name = "remotion-best-practices";
      src = inputs.remotion-skills;
      baseDir = "skills/remotion-best-practices";
    }
  ];

  allSkills = localSkills ++ remoteSkills;
  skillByName = listToAttrs (
    map (skill: {
      name = skill.name;
      value = skill;
    }) allSkills
  );

  # スキル → 実ソースパス
  skillSource = skill: if skill ? baseDir then "${skill.src}/${skill.baseDir}" else "${skill.src}";

  # 指定ツールのスキルディレクトリへのリンク群
  linksFor =
    tool:
    listToAttrs (
      map (name: {
        name = "${skillDirs.${tool}}/${name}";
        value = {
          source = skillSource skillByName.${name};
          recursive = true;
        };
      }) enabledSkills.${tool}
    );

  enabledTools = filter (tool: cfg.enable && cfg.${tool}.enable) (attrNames skillDirs);
  listedSkills = concatMap (tool: enabledSkills.${tool} or [ ]) (attrNames skillDirs);
in
{
  assertions = [
    {
      assertion = lib.all (name: builtins.hasAttr name skillByName) listedSkills;
      message = "dot.home.ai: エージェントの skills.nix に未定義のスキル名が含まれています";
    }
  ];

  home.file = mkMerge (map linksFor enabledTools);
}
