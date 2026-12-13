"""The shop's vendor files: the Tostada notifications library, minified from vendor/tostada.js as its
release ships it. Run by the scaffold with SITE_DIR set to the app's folder."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    sys.path.insert(0, str(HERE.parent / "lib"))
    import bundle
    out = Path(os.environ["SITE_DIR"]) / "public" / "vendor"
    out.mkdir(parents=True, exist_ok=True)
    text = bundle.minify((HERE / "vendor" / "tostada.js").read_text())
    (out / "tostada.min.js").write_text("/*! tostada v2.4.1 | MIT License */\n" + text + "\n")


if __name__ == "__main__":
    main()
