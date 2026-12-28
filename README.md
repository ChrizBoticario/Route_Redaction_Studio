# Route Redaction Studio

Route Redaction Studio is a Windows command-line research kit for comparing GPX privacy editors. It generates a synthetic route and checks an editor's export for the expected segment breaks, retained coordinates and minimal GPX structure.

A running club organizer wants to know if an editor cuts a private zone that the route crosses between GPS samples. The organizer generates the synthetic route, applies the zone in the editor and checks the downloaded GPX. A matching export has four segments and nine points, with the original route data removed except for those coordinates.

## Download, Install and Run

1. Open the [GitHub repository page](https://github.com/ChrizBoticario/Route_Redaction_Studio).
2. Install [Python for Windows](https://www.python.org/downloads/windows/) and [Git for Windows](https://git-scm.com/install/windows). Use Windows x64 and Python 3.11 or later with the `py` command. The kit uses the standard library.
3. Clone the repository in PowerShell. Change to the `Route_Redaction_Studio` directory. Run all later commands from this directory.

   ```powershell
   git clone https://github.com/ChrizBoticario/Route_Redaction_Studio.git
   Set-Location .\Route_Redaction_Studio
   py -3 --version
   ```

4. Generate the synthetic GPX in a new directory.

   ```powershell
   py -3 .\Codes\route_redaction_studio.py prepare .\Samples\route-check
   ```

5. Open `Samples/route-check/synthetic-route.gpx` in the editor. In an editor that accepts a circular zone, set latitude `0.0002`, longitude `0.0025` and radius `55 m`. Turn off endpoint trimming and simplification. Use the geometry-only GPX export if available. Preview the result and save the export as `Samples/route-check/export.gpx`. Use [the comparison procedure](Documentation/comparison.md) for editor settings.
6. Audit the export. This command uses the tested Konvi creator label. For another editor, use its expected generic GPX `creator` label.

   ```powershell
   $exportFile = '.\Samples\route-check\export.gpx'
   py -3 .\Codes\route_redaction_studio.py audit $exportFile --creator 'Konvi GPX Editor'
   ```

   The audit prints `Export PASS` or `Export FAIL`. Read the table to compare point counts and segment sizes. If the export fails, read **What failed** for details about route geometry, extra GPX content, or the creator label.

   Exit code `0` means the export matches. Exit code `1` means it differs. Exit code `2` means the input or command failed. Check `$LASTEXITCODE` in PowerShell. For a missing file, check the download location and run the audit again. Use a new directory name to repeat preparation.

## Dry run

```powershell
py -3 .\Codes\route_redaction_studio.py dry-run
```

The dry run accepts an authored reference and rejects a point-only baseline. It writes no GPX files. Use `--help` for command details.

## JSON output

Append `--json` to `prepare`, `audit`, or `dry-run` for machine-readable output. For `audit`, a result is written to standard output. Input errors are written to standard error. Exit codes are the same in both formats.

## Scope

Use the kit with its synthetic route. Remaining geometry can reveal a private location. See [the acceptance checks and input limits](Documentation/scope.md) and [the comparison method](Documentation/comparison.md).
