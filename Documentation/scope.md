# Research kit scope

Route organizers can use this Windows x64 command-line kit to compare GPX editors with one controlled route. The kit uses Python 3.11 or later and its standard library. The entry point is `py -3 .\Codes\route_redaction_studio.py` from the project root.

The kit generates a synthetic GPX 1.1 input and evaluates a separate editor's export. An editor provides the route preview and makes the edits. The audit compares the result against an authored reference. Use synthetic files for this workflow. Remaining route geometry can reveal a location.

## Scenario

The first segment has eight points. An edge crosses the zone between two outside samples. The route then enters the zone at an inside sample. The second source segment has two outside points. The protected circle has latitude `0.0002`, longitude `0.0025` and radius `55 m`. The expected result has segment lengths `2, 3, 2, 2` and nine original points in order. The result carries only coordinates, track structure and the declared tool creator. `Documentation/comparison.md` gives the coordinates and method.

## Acceptance contract 1.0

| ID | Action | Expected result |
| --- | --- | --- |
| AC-01 | Run `prepare .\Samples\case` | Create a new directory with one GPX. Report its location and the zone. A repeat fails and preserves the first GPX. |
| AC-02 | Run `audit EXPORT --creator LABEL` | Report the export's segment lengths, point count, strict structure check and exact geometry match. Return 0 for an exact match, 1 for a supported mismatch, or 2 for invalid input or an I/O failure. Audit leaves files unchanged. |
| AC-03 | Run `dry-run` | Accept an authored reference and reject a point-only baseline which bridges the zone. Print a summary. Use `--json` for a machine-readable result. Write no fixture files. |
| AC-04 | Audit invalid or unsupported input | Give a clear error without echoing route contents. Reject malformed XML, DTDs, unsupported GPX roots, over-limit files and invalid coordinates. |
| AC-05 | Compare an editor through its normal UI | Record reachability, settings, exported content check, source preservation and any limitation for one reachable editor. Record further comparators as evidence permits. |

Audit accepts UTF-8 GPX 1.1 of up to 256 KiB. It checks numeric WGS84 coordinates within their GPX ranges. Match results apply to this fixture and this coordinate sequence. Extra XML data, XML comments or processing instructions, and a creator other than the supplied label fail the structure check. Exit 1 means a structurally parsed file differs from the reference. Run `--help` to see the available commands.
