# PureRef は固定 URL で配布されておらず、download.php が発行する一時キー付き
# URL から取得する。nixpkgs 版 (2.1.3) はハッシュが古いままなので、手元では
# 現行版を固定ハッシュで取得する。
{
  lib,
  appimageTools,
  makeWrapper,
  runCommand,
  curl,
  gnugrep,
  cacert,
}:
let
  pname = "pureref";
  version = "2.1.4";
  homepage = "https://www.pureref.com";

  src =
    runCommand "PureRef-${version}.AppImage"
      {
        nativeBuildInputs = [
          curl
          gnugrep
          cacert
        ];
        outputHash = "sha256-7HhONcMLT7/Ntn+cG3jyYsIlvp4dRP8YvlvMRNLX+ZU=";
        outputHashMode = "flat";
      }
      ''
        key="$(curl -s -A 'nixpkgs/Please contact maintainers if there is an issue' '${homepage}/download.php' \
          | grep '%3D%3D' | cut -d '"' -f2)"
        curl -L '${homepage}/files/build.php?build=LINUX64.Appimage&version=${version}&downloadKey='"$key" \
          --output $out
      '';

  archive = appimageTools.extract { inherit pname version src; };
in
appimageTools.wrapType2 {
  inherit pname version src;

  nativeBuildInputs = [ makeWrapper ];

  extraInstallCommands = ''
    mv $out/bin/pureref $out/bin/PureRef
    ln -s $out/bin/PureRef $out/bin/pureref
    cp -r ${archive}/usr/share $out
    wrapProgram $out/bin/PureRef \
      --set QT_QPA_PLATFORM xcb \
      --unset QT_STYLE_OVERRIDE \
      --set FONTCONFIG_FILE /etc/fonts/fonts.conf
  '';

  meta = {
    description = "Reference Image Viewer";
    inherit homepage;
    license = lib.licenses.unfree;
    mainProgram = "PureRef";
    platforms = [ "x86_64-linux" ];
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
  };
}
