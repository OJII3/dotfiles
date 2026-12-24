{ ... }:
{
  nix.settings = {
    experimental-features = [
      "nix-command"
      "flakes"
    ];
    extra-substituters = [
      "https://cache.numtide.com"
      "https://attic-march7th.ojii3.dev/dsh"
    ];
    extra-trusted-public-keys = [
      "niks3.numtide.com-1:DTx8wZduET09hRmMtKdQDxNNthLQETkc/yaX7M4qK0g="
      "dsh:jtVNNzZh0VZhkSoY8z5Ad6dIP7177dOwNWgc7HY8LDw="
    ];
  };
}
