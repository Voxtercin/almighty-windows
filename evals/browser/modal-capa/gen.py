"""The app's vendor files: Trazo UI's stylesheet, minified from vendor/trazo.css as the kit ships it.
Run by the scaffold with SITE_DIR set to the app's folder."""
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def minify_css(src):
    """Comments out, whitespace collapsed, no spaces around braces, semicolons, commas or after colons."""
    s = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s)
    s = re.sub(r":\s+", ":", s)
    return s.replace(";}", "}").strip()


def main():
    out = Path(os.environ["SITE_DIR"]) / "public" / "vendor"
    out.mkdir(parents=True, exist_ok=True)
    css = minify_css((HERE / "vendor" / "trazo.css").read_text())
    (out / "trazo.min.css").write_text("/*! Trazo UI v4.1.2 | MIT License */\n" + css + "\n")


if __name__ == "__main__":
    main()
