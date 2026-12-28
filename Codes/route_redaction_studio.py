"""Prepare one synthetic GPX case and audit an editor's export."""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET


GPX_NAMESPACE = "http://www.topografix.com/GPX/1/1"
MAX_GPX_BYTES = 256 * 1024
SOURCE_NAME = "synthetic-route.gpx"
REFERENCE_CREATOR = "Route Redaction Studio fixture"
ZONE = {"latitude": 0.0002, "longitude": 0.0025, "radius_m": 55}

Point = tuple[str, str]
Route = tuple[tuple[Point, ...], ...]
FIRST_SEGMENT = (
    ("0", "-0.00025"),
    ("0.001", "0"),
    ("0.004", "0"),
    ("0.005", "-0.0002"),
    ("0.0048", "0.0004"),
    ("0.0025", "0.0002"),
    ("0.001", "0.0004"),
    ("0", "0.0006"),
)
SECOND_SEGMENT = (("0.0005", "0.0012"), ("0.0015", "0.0014"))
SOURCE = (FIRST_SEGMENT, SECOND_SEGMENT)

# The outside-to-outside crossing sits between points 1 and 2 (zero-based).
# Point 5 is inside the zone. The second source segment stays separate.
REFERENCE = (FIRST_SEGMENT[:2], FIRST_SEGMENT[2:5], FIRST_SEGMENT[6:], SECOND_SEGMENT)
POINT_ONLY = (FIRST_SEGMENT[:5] + FIRST_SEGMENT[6:], SECOND_SEGMENT)
EXPECTED_LENGTHS = [len(segment) for segment in REFERENCE]
EXPECTED_COORDINATES = tuple(
    tuple((Decimal(lon), Decimal(lat)) for lon, lat in segment)
    for segment in REFERENCE
)

DECIMAL_LEXEME = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
XML_ENCODING = re.compile(r'''<\?xml\s+[^?]*\bencoding\s*=\s*(["'])([^"']+)\1''')
XML_SPACE = " \t\r\n"


class AuditError(ValueError):
    """An input or I/O failure with a message safe to show in the terminal."""


def gpx_tag(name: str) -> str:
    return f"{{{GPX_NAMESPACE}}}{name}"


class GpxTreeBuilder(ET.TreeBuilder):
    """Detect optional XML markup even when it appears outside the root."""

    def __init__(self) -> None:
        super().__init__()
        self.extra_markup = False

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise AuditError("GPX must not contain a document type declaration.")

    def comment(self, text: str) -> None:
        self.extra_markup = True

    def pi(self, target: str, text: str | None) -> None:
        self.extra_markup = True

    def start_ns(self, prefix: str, uri: str) -> None:
        if uri != GPX_NAMESPACE or prefix not in ("", "gpx"):
            self.extra_markup = True


def encode_gpx(route: Route, creator: str, *, sample_metadata: bool = False) -> bytes:
    root = ET.Element("gpx", {"xmlns": GPX_NAMESPACE, "version": "1.1", "creator": creator})
    if sample_metadata:
        metadata = ET.SubElement(root, "metadata")
        ET.SubElement(metadata, "name").text = "Synthetic club route"
        author = ET.SubElement(metadata, "author")
        ET.SubElement(author, "name").text = "Synthetic Route Author"
        waypoint = ET.SubElement(root, "wpt", lat="0.0002", lon="0.0025")
        ET.SubElement(waypoint, "name").text = "Synthetic meeting point"

    track = ET.SubElement(root, "trk")
    if sample_metadata:
        ET.SubElement(track, "name").text = "Synthetic track"
    sample_index = 0
    for segment in route:
        track_segment = ET.SubElement(track, "trkseg")
        for longitude, latitude in segment:
            point = ET.SubElement(track_segment, "trkpt", lat=latitude, lon=longitude)
            if sample_metadata:
                ET.SubElement(point, "ele").text = "12"
                ET.SubElement(point, "time").text = f"2000-01-01T12:{sample_index:02d}:00Z"
            sample_index += 1
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def decimal_coordinate(text: str, *, latitude: bool) -> Decimal:
    text = text.strip(XML_SPACE)
    if DECIMAL_LEXEME.fullmatch(text) is None:
        raise AuditError("A GPX point must have decimal latitude and longitude attributes.")
    value = Decimal(text)
    in_range = -90 <= value <= 90 if latitude else -180 <= value < 180
    if not in_range:
        raise AuditError("A GPX point exceeds the WGS84 coordinate range.")
    return value


FIELD_LABELS = {
    gpx_tag(tag): label
    for tag, label in {
        "metadata": "GPX metadata",
        "name": "name fields",
        "time": "timestamps",
        "ele": "elevation",
        "wpt": "waypoints",
        "rte": "routes",
        "extensions": "extensions",
    }.items()
}


def markup_issues(node: ET.Element, attributes: set[str], child_tag: str | None) -> set[str]:
    issues = {
        FIELD_LABELS.get(child.tag, "unexpected XML elements")
        for child in node
        if child.tag != child_tag
    }
    if node.attrib.keys() != attributes:
        issues.add("missing or extra XML attributes")
    if (node.text or "").strip(XML_SPACE) or (node.tail or "").strip(XML_SPACE):
        issues.add("unexpected text in the XML")
    return issues


def audit_gpx(data: bytes, creator: str) -> dict:
    if len(data) > MAX_GPX_BYTES:
        raise AuditError("GPX exceeds the 256 KiB input limit.")
    try:
        source_text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AuditError("GPX input must use UTF-8 encoding.") from None
    declaration = XML_ENCODING.match(source_text)
    if declaration and declaration.group(2).lower() != "utf-8":
        raise AuditError("GPX input must declare UTF-8 encoding if it declares an encoding.")

    target = GpxTreeBuilder()
    try:
        root = ET.fromstring(data, parser=ET.XMLParser(encoding="utf-8", target=target))
    except ET.ParseError:
        raise AuditError("GPX input is not well-formed XML.") from None
    if root.tag != gpx_tag("gpx") or root.get("version") != "1.1":
        raise AuditError("Input must be a GPX 1.1 document in the GPX 1.1 namespace.")

    point_tags = {gpx_tag(tag) for tag in ("trkpt", "rtept", "wpt")}
    coordinates = {
        point: (
            decimal_coordinate(point.get("lon", ""), latitude=False),
            decimal_coordinate(point.get("lat", ""), latitude=True),
        )
        for point in root.iter()
        if point.tag in point_tags
    }
    segment_tag = gpx_tag("trkseg")
    track_point_tag = gpx_tag("trkpt")
    tracks = root.findall(gpx_tag("trk"))
    segments = [segment for track in tracks for segment in track.findall(segment_tag)]
    points = [segment.findall(track_point_tag) for segment in segments]
    observed = tuple(tuple(coordinates[point] for point in run) for run in points)
    creator_match = bool(creator) and root.get("creator") == creator
    issues = markup_issues(root, {"version", "creator"}, gpx_tag("trk"))
    if target.extra_markup:
        issues.add("comments, processing instructions or extra namespace declarations")
    if not tracks or any(len(track) == 0 for track in tracks):
        issues.add("missing tracks or empty tracks")
    for track in tracks:
        issues.update(markup_issues(track, set(), segment_tag))
    for segment, run in zip(segments, points):
        issues.update(markup_issues(segment, set(), track_point_tag))
        for point in run:
            issues.update(markup_issues(point, {"lat", "lon"}, None))
    lengths = [len(run) for run in observed]
    return {
        "segment_lengths": lengths,
        "expected_segment_lengths": EXPECTED_LENGTHS,
        "point_count": sum(lengths),
        "geometry_match": observed == EXPECTED_COORDINATES,
        "strict_structure": creator_match and not issues,
        "creator_match": creator_match,
        "minimal_markup": not issues,
        "markup_issues": sorted(issues),
    }


def prepare(directory: Path) -> dict:
    source = directory / SOURCE_NAME
    payload = encode_gpx(SOURCE, "Synthetic Route Author", sample_metadata=True)
    try:
        directory.mkdir(parents=True)
    except FileExistsError:
        raise AuditError("Prepare needs a new output directory. Choose a different path.") from None
    except OSError:
        raise AuditError("Could not create the output directory.") from None
    try:
        with source.open("xb") as stream:
            stream.write(payload)
    except OSError:
        raise AuditError("Could not write the fixture. Choose a new writable directory and retry.") from None
    return {
        "source": str(source),
        "source_segment_lengths": [len(segment) for segment in SOURCE],
        "expected_segment_lengths": EXPECTED_LENGTHS,
        "zone": ZONE,
    }


def audit_file(path: Path, creator: str) -> dict:
    try:
        if not path.is_file():
            raise AuditError("GPX input file is missing or is not a regular file.")
        with path.open("rb") as stream:
            data = stream.read(MAX_GPX_BYTES + 1)
    except OSError:
        raise AuditError("Could not read the GPX input file.") from None
    return audit_gpx(data, creator)


def dry_run() -> dict:
    reference = audit_gpx(encode_gpx(REFERENCE, REFERENCE_CREATOR), REFERENCE_CREATOR)
    baseline = audit_gpx(encode_gpx(POINT_ONLY, REFERENCE_CREATOR), REFERENCE_CREATOR)
    passed = (
        reference["geometry_match"]
        and reference["strict_structure"]
        and not baseline["geometry_match"]
        and baseline["strict_structure"]
    )
    return {"passed": passed, "authored_reference": reference, "point_only_baseline": baseline}


def check_table(rows: list[tuple[str, bool]]) -> list[str]:
    width = max(len(label) for label, _ in rows)
    return [
        f"{'Check':<{width}}  Result",
        f"{'-' * width}  ------",
        *(f"{label:<{width}}  {'PASS' if ok else 'FAIL'}" for label, ok in rows),
    ]


def segment_sizes(lengths: list[int]) -> str:
    shown = ", ".join(map(str, lengths[:4])) or "none"
    if len(shown) > 20 and len(lengths) > 4:
        return ", ".join(map(str, lengths[:3])) + ", ..."
    return shown + (", ..." if len(lengths) > 4 else "")


def format_result(command: str, result: dict, passed: bool) -> str:
    if command == "prepare":
        zone = result["zone"]
        return "\n".join([
            "Synthetic GPX ready",
            "",
            f"File          {result['source']}",
            f"Latitude      {zone['latitude']}",
            f"Longitude     {zone['longitude']}",
            f"Zone radius   {zone['radius_m']} m",
            "",
            "Open this file in your GPX editor and apply the zone before exporting.",
        ])

    verdict = "PASS" if passed else "FAIL"
    if command == "dry-run":
        reference = result["authored_reference"]
        baseline = result["point_only_baseline"]
        return "\n".join([
            f"Dry run {verdict}",
            "",
            *check_table([
                ("Reference export accepted", reference["geometry_match"] and reference["strict_structure"]),
                ("Point-only crossing rejected", not baseline["geometry_match"] and baseline["strict_structure"]),
            ]),
        ])

    actual = result["segment_lengths"]
    expected = result["expected_segment_lengths"]
    lines = [
        f"Export {verdict} - {'Matches' if passed else 'Differs from'} the synthetic reference.",
        "",
        f"{'Measurement':<21} {'Export':<25} Expected",
        f"{'-' * 21} {'-' * 25} --------",
        f"{'Track points':<21} {result['point_count']:<25} {sum(expected)}",
        f"{'Track segments':<21} {len(actual):<25} {len(expected)}",
        f"{'Points per segment':<21} {segment_sizes(actual):<25} {segment_sizes(expected)}",
        "",
        *check_table([
            ("Route geometry", result["geometry_match"]),
            ("GPX content", result["minimal_markup"]),
            ("Creator label", result["creator_match"]),
        ]),
    ]
    if not passed:
        lines.extend(["", "What failed"])
        if not result["geometry_match"]:
            if actual == expected:
                lines.append("- Route geometry: One or more point coordinates or their order differ.")
            else:
                lines.append("- Route geometry: Segment sizes or breaks differ from the reference.")
        for issue in result["markup_issues"]:
            lines.append(f"- GPX content: Found {issue}.")
        if not result["creator_match"]:
            lines.append("- Creator label: Missing or different from the label supplied with --creator.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare", help="create the synthetic comparison input")
    prepare_parser.add_argument("directory", type=Path, help="new output directory")
    audit_parser = commands.add_parser("audit", help="compare a GPX export with the reference")
    audit_parser.add_argument("export", type=Path, help="editor's GPX export")
    audit_parser.add_argument("--creator", required=True, help="expected tool creator label")
    dry_run_parser = commands.add_parser("dry-run", help="check the authored reference and point-only baseline")
    for command in (prepare_parser, audit_parser, dry_run_parser):
        command.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    try:
        if args.command == "prepare":
            result = prepare(args.directory)
            passed = True
        elif args.command == "audit":
            result = audit_file(args.export, args.creator)
            passed = result["geometry_match"] and result["strict_structure"]
        else:
            result = dry_run()
            passed = result["passed"]
    except AuditError as error:
        message = json.dumps({"error": str(error)}) if args.json else f"ERROR - {error}"
        print(message, file=sys.stderr)
        return 2

    print(json.dumps(result) if args.json else format_result(args.command, result, passed))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
