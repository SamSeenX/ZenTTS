class Zentts < Formula
  desc "Interactive CLI text-to-speech with local Kokoro-82M and online edge-tts"
  homepage "https://github.com/SamSeenX/ZenTTS"
  url "https://github.com/SamSeenX/ZenTTS/archive/refs/tags/v1.1.0.tar.gz"
  sha256 "REPLACE_WITH_SHA256_AFTER_PUSHING_TAG"
  license "MIT"

  depends_on "ffmpeg"
  depends_on "python@3.12"

  def install
    venv = libexec/"venv"
    system Formula["python@3.12"].opt_bin/"python3.12", "-m", "venv", venv
    system venv/"bin/pip", "install", "--no-cache-dir", buildpath
    bin.install_symlink venv/"bin/zentts"
    bin.install_symlink venv/"bin/tts"
  end

  def caveats
    <<~EOS
      ----------------------------------------------------------------------
      ZenTTS Installed Successfully!
      ----------------------------------------------------------------------

      Run ZenTTS interactively with:

        zentts

      (Alias: tts)

      On first run with Kokoro-82M, model weights download once to:

        ~/.cache/zentts/kokoro/

      ----------------------------------------------------------------------
    EOS
  end

  test do
    assert_match "Interactive CLI text-to-speech", shell_output("#{bin}/zentts --help")
  end
end
