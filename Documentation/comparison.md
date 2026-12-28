# GPX export comparison

## Method

Use the input from `prepare`. Both segments use synthetic coordinates. The coordinates in the tables are longitude and latitude, in that order, in decimal degrees.

| Index | Longitude | Latitude | Expected result |
| --- | ---: | ---: | --- |
| 0 | 0 | −0.00025 | Keep in run 1 |
| 1 | 0.001 | 0 | Keep in run 1 |
| 2 | 0.004 | 0 | Keep in run 2 |
| 3 | 0.005 | −0.0002 | Keep in run 2 |
| 4 | 0.0048 | 0.0004 | Keep in run 2 |
| 5 | 0.0025 | 0.0002 | Remove |
| 6 | 0.001 | 0.0004 | Keep in run 3 |
| 7 | 0 | 0.0006 | Keep in run 3 |
| 8 | 0.0005 | 0.0012 | Keep in run 4 |
| 9 | 0.0015 | 0.0014 | Keep in run 4 |

The protected circle has latitude `0.0002`, longitude `0.0025` and radius `55 m`. Near the equator, `0.0002°` is approximately `22.24 m`. The edge from point 1 to point 2 crosses the circle despite both points being about `168 m` from the center. The two edges incident to point 5 also cross the circle. Each expected run contains at least two source points. Run 4 preserves the second source segment.

The reference preserves those four runs in order and adds no points. A point-only filter can leave the edge from point 1 to point 2. A filter that joins points 4 and 6 after removing point 5 creates another edge through the zone. Compare exact run coordinates and lengths with the reference. Inspect every field outside this geometry. The kit checks the declared generic creator and rejects optional content.

## Konvi GPX Editor

1. Open [Konvi GPX Editor](https://konvi.ch/geo/gpx-editor/).
2. Select **Open GPX files**. Open the synthetic GPX.
3. Open **Privacy**.
4. Add a circle with latitude `0.0002`, longitude `0.0025` and radius `55 m`.
5. Preview the zone. Apply the cut.
6. Open **Export…**. Select **Only geometry (strict)**. Leave elevation off. Download the GPX.
7. Run the audit against the download.

Keep the optional map background off. The editor documents browser-local editing. Audit results apply to the tested settings and one synthetic route.

## Observed comparison

| Tool | Check | Result |
| --- | --- | --- |
| [Konvi GPX Editor](https://konvi.ch/geo/gpx-editor/) | Browser preview and GPX export from the generated fixture | Four runs `2, 3, 2, 2` and nine exact points. The strict structure check passed. The same scenario completed with the browser context offline after page load. |
| [1Stop Tools GPX Privacy Zone Remover](https://1stop.tools/tools/gpx-privacy-zone-remover/) | Same circle. Endpoint trimming and timestamp retention off. | Three runs `5, 2, 2`. The first run retained the edge through the zone. The GPX kept the track name and elevation. |
| [PCDIY GPX Privacy Scrubber](https://pcdiy.com/en/gpx-privacy-scrubber) | Live controls and provider documentation | The new-zone selector offered `300 m`, `500 m` and `1000 m`. A matched export at `55 m` was outside that selector's presets. The provider documents elevation retention. |
| [gpx.studio](https://gpx.studio/help/toolbar/scissors) | Provider documentation | Manual crop and split can preserve separate segments. No matched export was run. |
| [Track Privacy Redactor](https://teck-tani.com/en/track-privacy-redactor) | Direct page request | HTTP 410 with a retirement notice. |

## References

- A GPX track segment represents a continuous span of track data. [Topografix GPX 1.1 schema](https://topografix.com/GPX/1/1/)
- Platform map visibility applies within the service. [Strava map visibility](https://support.strava.com/en-us/articles/15402012-how-do-i-edit-my-map-visibility-on-strava)
- Retained route shape and metadata can reveal an endpoint despite privacy zones. [Dhondt et al., ACM CCS 2022](https://doi.org/10.1145/3548606.3560616)
- The local audit reads a bounded UTF-8 XML file. Its GPX rules target the fixture export. [Python XML processing](https://docs.python.org/3.11/library/xml.html)
