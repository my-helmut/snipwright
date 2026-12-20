"""Convert the legacy VideoReDo output profile XML (DefaultProfiles.OP.XML)
into the JSON profile format used by the current Snipwright app.

The current app's profile objects are persisted via OutputProfile.to_dict()
(see src/addons/output_profiles.py).  This script parses the legacy XML
and emits the equivalent JSON, mapping each legacy parameter onto the
closest current profile field.
Created with the assistance of AI
"""

import argparse
import json
import xml.etree.ElementTree as ET

XML_PATH = "DefaultProfiles.OP.XML"
OUTPUT_PATH = "profiles_from_xml.json"

# Mapping from legacy FileType to the current container keys
FILETYPE_TO_CONTAINER = {
    "MPG": "match",
    "TS": "match",
    "Elementary": "match",
    "WTV": "match",
    "TiVo": "match",
    "TiVo-TS": "match",
    "M2TS": "match",
    "REC": "match",
    "DVRMS": "match",
    "MXF": "match",
    "MKV": "mkv",
    "MP4": "mp4",
}


def _child_text(elem, tag, default=""):
    """Text of a direct child, or default."""
    if elem is None:
        return default
    child = elem.find(tag)
    if child is None or child.text is None:
        return default
    return (child.text or "").strip()


def _int_text(elem, tag, default=0):
    value = _child_text(elem, tag)
    try:
        return int(value)
    except ValueError:
        return default


def convert_profile(prof_elem):
    """Convert one <VRDOutputProfile> element into the current JSON profile dict."""
    name = _child_text(prof_elem, "Name", "Profile")

    # --- Container -----------------------------------------------------
    file_type = _child_text(prof_elem, "FileType", "")
    container = FILETYPE_TO_CONTAINER.get(file_type, "match")

    # --- Video ----------------------------------------------------------
    video_attrs = prof_elem.find("VideoAttributes")
    video_encoder = _child_text(video_attrs, "Encoder", "Match")
    if video_encoder == "H264":
        video = "hevc"
    elif video_encoder == "None":
        video = "none"
    else:  # Match / Auto / anything else -> copy
        video = "copy"

    aspect_ratio = _child_text(video_attrs, "AspectRatio", "No Change")
    if aspect_ratio == "16:9":
        aspect = "16:9"
    else:
        aspect = "source"

    # EncodeDimensions -> resize, only meaningful when something is
    # actually re-encoded (hevc).  (0, 0) means "source".  Width/Height sit
    # nested inside <EncodeDimensions>.
    resize = [0, 0]
    if video == "hevc":
        dims = video_attrs.find("EncodeDimensions")
        if dims is not None:
            width = _int_text(dims, "Width")
            height = _int_text(dims, "Height")
            if width > 0 and height > 0:
                resize = [width, height]

    # --- Audio ----------------------------------------------------------
    audio_attrs = prof_elem.find("AudioAttributes")
    audio_encoder = _child_text(audio_attrs, "Encoder", "Auto")
    if audio_encoder == "AAC":
        audio = "aac"
    elif audio_encoder == "None":
        audio = "none"
    else:  # Auto / Match -> smart copy
        audio = "copy"
    audio_bitrate = _int_text(audio_attrs, "Bitrate", 0)

    # --- Output directory ------------------------------------------------
    output_dir = _child_text(prof_elem, "DefaultOutputDir", "")

    enabled = prof_elem.get("enabled", "true").lower() == "true"

    return {
        "name": name,
        "container": container,
        "audio": audio,
        "audio_bitrate": audio_bitrate,
        "aspect": aspect,
        "crop_mode": "none",
        "crop": [0, 0, 0, 0],
        "resize": resize,
        "video": video,
        "preset": "faster",
        "crf": -1,          # CRF_AUTO
        "gop_seconds": 0,   # GOP_AUTO
        "audio_sync_ms": 0,
        "downmix": "keep",
        "level_mode": "none",
        "level_value": -23.0,
        "output_dir": output_dir,
        "favourite": False,
        "enabled": enabled,
        "builtin": True,   # legacy profiles are permanent defaults
    }


def convert_xml(xml_path=XML_PATH, output_path=OUTPUT_PATH):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    profiles = [convert_profile(p) for p in root if p.tag == "VRDOutputProfile"]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"profiles": profiles}, f, indent=2, ensure_ascii=False)
    return profiles


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert legacy VideoReDo output profiles (DefaultProfiles.OP.XML) into the JSON format used by the current Snipwright app."
    )
    parser.add_argument(
        "--src",
        default=XML_PATH,
        help="Path to the source XML file (default: %s)" % XML_PATH,
    )
    parser.add_argument(
        "--dest",
        default=OUTPUT_PATH,
        help="Path to the output JSON file (default: %s)" % OUTPUT_PATH,
    )
    args = parser.parse_args()
    profiles = convert_xml(xml_path=args.src, output_path=args.dest)
    print("Converted %d profile(s) -> %s" % (len(profiles), args.dest))
