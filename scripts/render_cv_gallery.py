"""Capture versioned thumbnails and optional reference-comparison images from Jinja HTML."""

import argparse
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
A4 = (794, 1123)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, help="Directory for full-size gallery images.")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "apps/api"))
    from app.core.cv_templates import TEMPLATES
    from app.rendering.gallery_sample import sample_html

    thumbs = ROOT / "apps/web/public/cv-templates"
    thumbs.mkdir(parents=True, exist_ok=True)
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        try:
            page = browser.new_page(
                viewport={"width": A4[0], "height": A4[1]},
                device_scale_factor=1,
                offline=True,
                java_script_enabled=False,
            )
            for (key, version), template in TEMPLATES.items():
                page.set_content(sample_html(key, version), wait_until="load")
                with Image.open(BytesIO(page.screenshot(animations="disabled"))) as rendered:
                    if args.evidence and template.get("design"):
                        rendered.save(args.evidence / f"{key}.webp", "WEBP", quality=89)
                    thumbnail = rendered.resize((360, 509), Image.Resampling.LANCZOS)
                    thumbnail.save(thumbs / f"{key}-v{version}.webp", "WEBP", quality=83)
                print(f"{key} v{version}")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
