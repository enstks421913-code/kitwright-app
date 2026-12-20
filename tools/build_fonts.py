#!/usr/bin/env python3
"""Reproducible font pipeline for Kitwright.

Downloads OFL fonts from the google/fonts repository, instantiates variable
fonts to static weights, subsets them to Latin (+ punctuation), and writes the
result to static/fonts/. Run from the project root:

    python3 tools/build_fonts.py

Requires: fonttools. Fonts remain under the SIL Open Font License (license
texts are saved alongside the fonts as OFL-*.txt).
"""
import os
import urllib.parse
import urllib.request

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "fonts")
CACHE = "/tmp/kitwright_fonts_src"
RAW = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

UNICODES = (
    "U+0020-007E,U+00A0-00FF,U+2013-2014,U+2018-201A,U+201C-201E,"
    "U+2022,U+2026,U+2030,U+2039-203A,U+20AC,U+2122,U+2192-2193,U+2197,"
    "U+00D7,U+00B1,U+2011"
)

# output name -> (source folder/file, wght instance or None, license folder)
JOBS = [
    ("InstrumentSerif-Regular.ttf", "instrumentserif/InstrumentSerif-Regular.ttf", None, "instrumentserif"),
    ("InstrumentSerif-Italic.ttf", "instrumentserif/InstrumentSerif-Italic.ttf", None, "instrumentserif"),
    ("DMSerifDisplay-Regular.ttf", "dmserifdisplay/DMSerifDisplay-Regular.ttf", None, "dmserifdisplay"),
    ("DMSerifDisplay-Italic.ttf", "dmserifdisplay/DMSerifDisplay-Italic.ttf", None, "dmserifdisplay"),
    ("ArchivoBlack-Regular.ttf", "archivoblack/ArchivoBlack-Regular.ttf", None, "archivoblack"),
    ("SpaceGrotesk-Medium.ttf", "spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf", 500, "spacegrotesk"),
    ("SpaceGrotesk-Bold.ttf", "spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf", 700, "spacegrotesk"),
    ("Inter-Regular.ttf", "inter/Inter%5Bopsz%2Cwght%5D.ttf", 400, "inter"),
    ("Inter-Medium.ttf", "inter/Inter%5Bopsz%2Cwght%5D.ttf", 500, "inter"),
    ("Inter-SemiBold.ttf", "inter/Inter%5Bopsz%2Cwght%5D.ttf", 600, "inter"),
    ("Inter-Bold.ttf", "inter/Inter%5Bopsz%2Cwght%5D.ttf", 700, "inter"),
    ("IBMPlexMono-Regular.ttf", "ibmplexmono/IBMPlexMono-Regular.ttf", None, "ibmplexmono"),
    ("IBMPlexMono-Medium.ttf", "ibmplexmono/IBMPlexMono-Medium.ttf", None, "ibmplexmono"),
]


def fetch(rel_path, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return dest
    # Already-escaped paths pass through; plain paths get quoted.
    url = RAW + rel_path
    print("  download", url)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "kitwright-font-build"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        f.write(r.read())
    return dest


def main():
    os.makedirs(OUT, exist_ok=True)
    licenses_done = set()
    for out_name, src_rel, wght, lic_dir in JOBS:
        src_key = src_rel.replace("%5B", "[").replace("%5D", "]").replace("%2C", ",")
        src_path = os.path.join(CACHE, src_key.replace("/", "__"))
        fetch(src_rel, src_path)
        target = os.path.join(OUT, out_name)
        if os.path.exists(target) and os.path.getsize(target) > 1000:
            print("skip (exists):", out_name)
        else:
            f = TTFont(src_path)
            if wght is not None and "fvar" in f:
                loc = {"wght": wght}
                if any(a.axisTag == "opsz" for a in f["fvar"].axes):
                    loc["opsz"] = 14
                f = instancer.instantiateVariableFont(f, loc, inplace=False)
            tmp = target + ".tmp.ttf"
            f.save(tmp)
            opts = subset.Options()
            opts.layout_features = ["*"]
            opts.name_IDs = [1, 2, 3, 4, 6]
            opts.notdef_outline = True
            opts.recalc_bounds = True
            opts.drop_tables += ["DSIG"]
            font = subset.load_font(tmp, opts)
            subsetter = subset.Subsetter(options=opts)
            subsetter.populate(unicodes=subset.parse_unicodes(UNICODES))
            subsetter.subset(font)
            subset.save_font(font, target, opts)
            os.remove(tmp)
            print("built", out_name, f"{os.path.getsize(target) // 1024}KB")
        if lic_dir not in licenses_done:
            lic_dest = os.path.join(OUT, f"OFL-{lic_dir}.txt")
            if not os.path.exists(lic_dest):
                try:
                    fetch(f"{lic_dir}/OFL.txt", lic_dest)
                except Exception as e:  # license failure should not break the build
                    print("  license fetch failed:", lic_dir, e)
            licenses_done.add(lic_dir)


if __name__ == "__main__":
    main()
