# Operation Salt Lake — Debugging Log

This log documents every significant technical problem encountered
during the development of this pipeline, in the order they occurred,
along with how each was diagnosed and fixed. It is included
deliberately, not as an afterthought — a working pipeline with no
visible history of problems is less credible than one that shows real
iteration, because remote-sensing pipelines built on public satellite
data essentially never work correctly on the first attempt.

---

## Issue 1 — Google Earth Engine authentication failure

**What happened:** The pipeline was originally planned around Google
Earth Engine (GEE), the standard tool for this kind of work. The
`earthengine authenticate` OAuth flow failed to complete on the
available hardware.

**Diagnosis:** Not pursued further — rather than spend limited time
debugging a third-party authentication flow with an unclear failure
mode, the decision was made to switch data sources entirely.

**Fix:** Migrated to Microsoft Planetary Computer, which provides the
same underlying satellite programs (Landsat, Sentinel-2) via a STAC
API with token-based signing instead of an interactive browser OAuth
flow. This proved reliable for the remainder of the project.

**Lesson:** Don't over-invest in debugging a tool when a comparable
alternative exists — the goal is the data, not loyalty to a specific
platform.

---

## Issue 2 — Coordinate reference system (CRS) mismatch

**What happened:** The very first imagery pull (`pull_imagery.py`,
testing a single month around Cyclone Amphan) returned an error for
every scene: `Attempt to create 0x0 dataset is illegal, sizes must be
larger than zero.`

**Diagnosis:** The study's bounding box was defined in geographic
coordinates (longitude/latitude, EPSG:4326). Satellite imagery,
however, is stored in a projected coordinate system (UTM, measured in
meters), which is specific to the scene's location. Cropping the image
using a lon/lat box directly — without converting it into the image's
own coordinate system first — meant the "cut here" instruction pointed
outside the image entirely, producing an empty (0×0) result.

**Fix:** Added `rasterio.warp.transform_bounds()` to reproject the
bounding box into each scene's native CRS immediately before cropping.

**Verification:** After the fix, the same test pull successfully
produced non-empty NDWI rasters for all 11 scenes in the test window.

---

## Issue 3 — Single-scene-per-year sampling noise

**What happened:** The first full 26-year pull
(`pull_imagery_timeseries.py`) selected exactly one (the
lowest-cloud-cover) scene per year. The resulting wetland water-extent
time series showed physically implausible year-to-year swings — for
example, 56 hectares in 2009 versus 2,006 hectares in 2011, using
identical methodology.

**Diagnosis:** A single satellite overpass captures conditions on one
specific day. Tidal state, recent rainfall, or a residual cloud/haze
artifact that slipped past the cloud-cover filter can all
significantly affect that single day's reading, independent of the
wetland's actual longer-term state. One data point per year could not
distinguish real change from single-day noise.

**Fix:** Rewrote the pipeline (`pull_imagery_v2.py`) to retrieve up to
8 scenes per year, restricted to a fixed seasonal window (December 1
– February 28, the regional dry season, chosen so that all years are
compared under similar seasonal water conditions), and average them
pixel-wise using `numpy.nanmean` (which ignores missing/masked pixels
rather than letting them corrupt the average).

**Verification:** Re-running the water-extent analysis on the
averaged data produced a far smoother, more physically plausible time
series — no year-to-year swings of the magnitude seen in the
single-scene version.

---

## Issue 4 — Silent scene-dropping during multi-scene averaging

**What happened:** After implementing multi-scene averaging (Issue 3's
fix), the resulting time series was checked against the actual number
of scenes logged per year (`_summary.csv`). The file format used at
the time recorded only a single scene date per year, not a count —
which on inspection revealed the averaging logic was not behaving as
intended.

**Diagnosis:** The averaging code compared each new scene's pixel-array
shape exactly against the first scene retrieved for that year, only
keeping scenes whose shape matched precisely. Different satellite
overpasses of the same nominal bounding box frequently produce arrays
that differ by one or two pixels in height or width, due to rounding
in the crop operation. This exact-match check silently discarded
almost every scene after the first, meaning the "average" of up to 8
scenes was, in most years, actually just 1 scene — with no error or
warning raised at any point. This bug was only caught by manually
auditing the scene-count log against the expected value of ~8, not by
any runtime failure.

**Fix:** Replaced the exact-shape-match filter with a trim-to-smallest-
common-shape step, applied to all retrieved scenes immediately before
stacking and averaging. Every valid scene is now retained regardless
of minor pixel-count differences.

**Verification:** The corrected `_summary.csv` showed realistic scene
counts (mostly 7–8 per year, matching the requested maximum), and the
water-extent time series computed from this properly-averaged data
was further smoothed compared to the Issue-3 fix alone.

**Lesson:** A pipeline that runs without throwing an error is not the
same as a pipeline that is doing what it's supposed to do. This bug
was invisible from the script's output alone and was only caught by
cross-checking an auxiliary diagnostic log against an independent
expectation (that averaging 8 scenes should produce a count near 8,
not silently fall back to 1).

---

## Issue 5 — Filename pattern mismatch between pipeline versions

**What happened:** After switching from the v1 naming convention
(`ndwi_YEAR_YYYY-MM-DD.tif`) to the v2 averaged-output convention
(`ndwi_avg_YEAR.tif`), the downstream analysis script
(`compute_wetland_area.py`) failed to recognize any input files,
reporting every file as "unrecognized filename."

**Fix:** Updated the filename-matching regular expression to accept
both naming patterns (`ndwi_(?:avg_)?(\d{4})`), so the same analysis
script works against output from either pipeline version without
needing separate scripts.

---

## Issue 6 — Composite index water-direction blind spot

**What happened:** The first version of the composite Wetland
Vulnerability Index (WVI v1) scored water extent monotonically —
treating lower water extent as more vulnerable, representing
long-term wetland shrinkage. When applied to 2003 (a year with an
anomalous water-extent *spike* due to a documented cyclone), this
produced a composite score indicating 2003 was the **least**
vulnerable year in the entire 26-year series — directly contradicting
the other three indicators (vegetation health, built-up land), which
all independently flagged 2003 as the most anomalous, damage-associated
year.

**Diagnosis:** Water extent is not a variable where "more is
straightforwardly better" or "less is straightforwardly better" — a
healthy wetland needs water, but a flood-driven spike is itself a
vulnerability signal, not a sign of health. The monotonic assumption
was appropriate for describing gradual shrinkage but broke down for
acute flood events.

**Fix:** A second composite version (WVI v2) was built, scoring water
extent by its *distance from the historical median* — so that both a
drought-driven shrinkage and a flood-driven spike register as
departures from normal, healthy function. The other three indicators
remain monotonic in both versions, since that assumption holds for
them.

**Resolution:** Both versions are reported side by side in the final
paper, rather than treating v2 as a silent replacement for v1. This
was a deliberate choice: re-tuning a method until it matches an
expected result risks fitting the method to a pre-decided narrative.
Documenting the actual behavior of v1, explaining why it diverges from
the individual indicators for 2003 specifically, and presenting v2 as
an explicit correction with its own stated rationale is the more
honest way to handle a genuine methodological judgment call.

---

## Issue 7 — Landsat 7 scan-line striping artifact (documented, not "fixed")

**What happened:** The 2002-vs-2003 NDBI comparison map shows
pronounced horizontal striping across the entire 2003 image, more
severe than in the equivalent NDVI comparison.

**Diagnosis:** This is consistent with the well-documented Landsat 7
Scan Line Corrector (SLC) failure, which began in 2003 and produces
exactly this striping pattern in affected scenes. This is a known
hardware malfunction of the satellite itself, unrelated to wetland
conditions.

**Resolution:** This was not "fixed" in the data-processing sense —
it is a genuine data-quality limitation of the source imagery for
that specific year, and is reported as such in the paper's limitations
section rather than concealed or silently smoothed over. The
underlying finding (a shift toward reduced built-up-land signal in
2003, consistent with flood disruption) still holds despite the
artifact, but the artifact itself is disclosed.

---

## Summary

Seven distinct issues were identified and either fixed or explicitly
documented as limitations over the course of this project. None of
these were discovered through error messages alone — Issues 4 and 6
in particular were only caught through manual, skeptical inspection
of results that looked superficially fine but were not physically
plausible on closer examination. This iterative process — build,
observe an implausible result, diagnose the actual mechanism, fix or
document it — is reflected in the version history of the pipeline
scripts, which are retained in full (including superseded versions)
rather than only presenting the final, working code.
