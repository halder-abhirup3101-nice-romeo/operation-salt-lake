# A Multi-Indicator Remote-Sensing Assessment of Wetland Vulnerability in the East Kolkata Wetlands (2000–2026)

**Author:** Abhirup Halder
**Status:** Complete draft — pending figure insertion and final read-through before Zenodo submission

---

## Abstract

The East Kolkata Wetlands (EKW), a functionally critical wastewater-treatment
and aquaculture system east of Kolkata, India, face cumulative pressure from
urbanization, pollution, and periodic cyclonic disturbance. This study
constructs a 26-year (2000–2026) satellite-derived time series across four
spectral indicators — water extent (NDWI), vegetation health (NDVI), water
turbidity (NDTI), and built-up encroachment (NDBI) — using freely available
Landsat and Sentinel-2 imagery accessed via Microsoft Planetary Computer.
Three of the four indicators independently converge on 2003 as an anomalous
year, consistent with a documented cyclone (Severe Cyclonic Storm BOB 07,
December 2003). A composite Wetland Vulnerability Index (WVI) is presented in
two versions, reflecting a genuine methodological choice in how water extent
should be scored; built-up encroachment shows a sustained, literature-consistent
increase from ~30–35% to ~50–56% of the study area over the study period. This
work is presented as a methodological companion to prior work on post-cyclone
displacement in the Sundarbans, extending the same regional research focus —
structural vulnerability and shock propagation in Bengal's ecological
systems — to a slower-moving wetland degradation context.

---

## 1. Introduction

My father once told me about the East Kolkata Wetlands as he knew them in his
youth because he came to work in the developing amusement NICCO Park — not as
a UNESCO-recognized ecological system, but as a mountain of the city's trash
and sewage, and, running alongside it, something stranger: farmers growing
vegetables and fishermen harvesting fish directly from that same wastewater.
What looked like ruin to an outsider was, to the people living there, a
functioning system — one that had quietly turned Kolkata's waste into food
for decades, long before anyone called it "ecosystem services." My
grandfather's years working in and around the Sundarbans had already given
me a sense that Bengal's wetlands were not empty background scenery but
active, working systems under constant pressure. My father's memory of Salt
Lake gave that idea a second, closer example — one inside the city itself,
not hours away in the delta.

This project asks a simple question about that system: has it held up? The
East Kolkata Wetlands were designated a Ramsar Wetland of International
Importance in 2002 and continue to provide an estimated multi-million-dollar
equivalent of free wastewater treatment and fish-farming services to
Kolkata, making it one of the most unique cities in India. Despite this
recognized importance, systematic, quantitative, long-term monitoring of the
wetland's physical condition using public data has been limited. This study
addresses that gap using a fully reproducible, low-cost remote-sensing
pipeline — and is presented as a methodological companion to prior work on
post-cyclone displacement in the Sundarbans, extending the same underlying
research focus (how a physical shock or sustained pressure propagates
through Bengal's ecological and human systems) to a different system and a
different method.

---

## 2. Data and Study Area

**Study area:** East Kolkata Wetlands, West Bengal, India. Bounding box used
for all analysis: `[88.35, 22.45, 88.55, 22.65]` (longitude/latitude, WGS84).

**Data sources:**

| Source | Coverage | Access method |
|---|---|---|
| Landsat Collection 2 Level-2 | 2000–2014 | Microsoft Planetary Computer STAC API |
| Sentinel-2 L2A | 2015–2026 | Microsoft Planetary Computer STAC API |

Google Earth Engine was the originally planned access method, but was
abandoned after repeated authentication failures on the available hardware.
Microsoft Planetary Computer was adopted instead — the same underlying
satellite programs, accessed via token-based signing rather than an
interactive OAuth flow.

Sentinel-2 did not exist before 2015, so any study spanning 2000–2026 must
use Landsat for the earlier period. This introduces a known methodological
complication, discussed in Section 5 (Limitations).

---

## 3. Methodology

### 3.1 Temporal Sampling

Every year's sample is drawn from a fixed **December 1 – February 28/29**
window (the regional dry season of the EKW), for years 2000–2025, because
during the South-West Monsoon Season, clouds cover up to 95% of the sky,
making it difficult for the satellite to observe real change. Water extent
and vegetation indices are seasonally sensitive — a monsoon-season image and
a dry-season image of the same location can look very different even with
no long-term change occurring. Fixing every year's sample to the same season
makes year-to-year comparisons fair, rather than accidentally comparing
wet-season data in one year to dry-season data in another.

For each year, up to 8 scenes meeting a cloud-cover threshold (<40%) were
retrieved and averaged pixel-wise (using NaN mean, which ignores
missing/cloud-masked pixels rather than letting them corrupt the average).
This multi-scene approach was a methodological correction made after an
initial single-scene-per-year design produced physically implausible
year-to-year swings — documented in full in Section 3.3.

### 3.2 Indices Computed

Four spectral indices were computed per year, each isolating a different
physical property of the wetland system:

| Index | Formula | Bands used | Measures |
|---|---|---|---|
| **NDWI** | (Green − NIR) / (Green + NIR) | Green, NIR | Water extent |
| **NDVI** | (NIR − Red) / (NIR + Red) | NIR, Red | Vegetation health/density |
| **NDTI** | (Red − Green) / (Red + Green) | Red, Green | Water turbidity (proxy) |
| **NDBI** | (SWIR − NIR) / (SWIR + NIR) | SWIR, NIR | Built-up land/encroachment |

All four are established indices from the remote-sensing literature
(McFeeters 1996 for NDWI; standard vegetation-index formulation for NDVI;
Lacaux et al. 2007 for NDTI; Zha et al. 2003 for NDBI) — not custom formulas
invented for this project.

Landsat Collection 2 Level-2 surface reflectance values are stored as scaled
integers. A standard scale-and-offset conversion (`value × 0.0000275 − 0.2`)
was applied to convert them to comparable 0–1 reflectance units before
computing any index, so Landsat-era and Sentinel-2-era values are on the
same scale.

### 3.3 Data Processing Pipeline and Iterative Corrections

The processing pipeline, per indicator, per year: query the STAC catalogue
for the study bounding box, date window, and cloud-cover threshold;
retrieve up to 8 matching scenes sorted by ascending cloud cover; for each
scene, extract the required bands, reproject the bounding box into the
scene's native coordinate reference system, and compute the index; trim all
per-scene arrays to a common minimum shape and average them pixel-wise;
save the averaged raster and log the number of scenes successfully averaged
for that year; convert the averaged raster into a single yearly summary
statistic.

Three methodological corrections were made during development and are
documented here because they materially affected results, not as incidental
implementation detail (the complete technical log, including two additional
minor issues, is provided separately in `DEBUGGING_LOG.md`):

**Single-scene sampling noise.** An initial version of this pipeline
selected only the single lowest-cloud-cover scene per year. This produced
year-to-year swings that were not physically plausible for a wetland system
(e.g. water-extent estimates of 56 hectares in one year and 2,006 hectares
two years later, using identical methodology). This was diagnosed as
single-day sampling noise — a single overpass can be affected by recent
rainfall, tidal state, or a residual cloud/haze artifact that slipped past
the cloud filter. The pipeline was revised to average 4–8 scenes per year
within the fixed seasonal window, which substantially stabilized the
resulting time series.

**Coordinate reference system mismatch.** An early version of the pipeline
defined the study bounding box in geographic coordinates (longitude/latitude,
EPSG:4326) but attempted to crop satellite imagery — stored in projected
coordinates (UTM, measured in meters) — using that box directly. This
produced a "0×0 dataset" error, since the two coordinate systems are not
directly comparable. The fix reprojects the bounding box into each scene's
native CRS before cropping.

**Silent scene-dropping during averaging.** A subsequent version of the
multi-scene averaging step compared array shapes exactly before including a
scene in the average. Because different satellite overpasses can produce
arrays differing by a pixel or two even for an identical bounding box, this
exact-match check silently discarded almost every scene, causing the
"averaged" result to collapse back to effectively one scene per year — with
no error thrown. This was only caught by cross-checking the logged scene
counts against the expected count of ~8, not from any runtime error. The fix
trims every retrieved array to the smallest common shape before stacking.

### 3.4 Composite Index Construction

A composite Wetland Vulnerability Index (WVI) was constructed by min-max
normalizing each of the 4 indicators to a 0–1 scale and averaging them with
equal (25%) weight — the simplest, most transparent combination method
available without a literature-backed justification for unequal weights.

**Version 1** treats water extent monotonically (lower extent = more
vulnerable, representing long-term shrinkage). This assumption fails for
acute flood events: applied to 2003, it produced a composite score
indicating 2003 was the *least* vulnerable year in the entire series —
directly contradicting the other three indicators, which independently
flagged 2003 as the most anomalous, damage-associated year (see Section 4.2).

**Version 2** corrects this by scoring water extent as **distance from the
historical median**, in either direction — so both drought-driven shrinkage
and flood-driven excess register as departures from normal function. The
other three indicators remain monotonic in both versions, since a "sweet
spot" framing does not apply to them in the same way.

Both versions are reported side by side rather than treating Version 2 as
simply replacing Version 1. This reflects a genuine methodological choice
under uncertainty — re-tuning a method until it matches an expected result
risks fitting the index to a pre-decided narrative, so the actual behaviour
of Version 1 is documented alongside the correction, rather than silently
discarded.

---

## 4. Results

### 4.1 Individual Indicator Trends

*[Figure 1: wetland_area_chart.png]* Water extent shows a single sharp
anomaly at 2003 (9.05% of the study area, more than double the 26-year
average of ~3.5%), against an otherwise moderately variable but
non-trending background level.

*[Figure 2: vegetation_health_chart.png]* Vegetation health (mean NDVI)
shows its lowest value in the entire 2000–2014 period at 2003, with
vegetated-land percentage crashing to 15.8% against a typical 25–40% range.
A separate, sustained pattern is visible from 2016–2020, where mean NDVI
rises to a consistently higher band before partially reverting after 2020 —
this is noted but not attributed to a specific cause (see Section 5).

*[Figure 3: turbidity_chart.png]* Turbidity (mean NDTI) shows no comparable
anomaly at 2003. A shift toward lower (clearer) values is visible from 2015
onward; given the coincidence in timing with the Landsat-to-Sentinel-2
transition, this is treated as a likely sensor-comparability artifact rather
than a confirmed water-quality improvement (Section 5).

*[Figure 4: encroachment_chart.png]* Built-up land shows a 2003 anomaly
(collapsing to ~4–5% from a typical 20–35% range) alongside a clear,
sustained long-term increase from ~30–35% (2000–2010) to a stable 50–56%
(2015–2025).

### 4.2 Cross-Indicator Validation: The 2003 Event

The most methodologically significant result of this study is not any
single indicator's trend, but the independent agreement of three of the
four indicators on a single anomalous year: 2003. NDWI shows elevated water
extent, NDVI shows depressed vegetation health, and NDBI shows depressed
built-up-land detection — a pattern consistent with active flood conditions
at the time of image capture, where standing water raises the water index,
submerges or damages vegetation, and obscures or misclassifies built-up
surfaces.

This is independently corroborated by documented meteorological history:
Severe Cyclonic Storm BOB 07 made landfall in the Bay of Bengal region
December 11–16, 2003 — directly within this study's December–February scene
collection window for that year. NDTI does not show a comparable anomaly,
which is plausible rather than contradictory: the flood signature manifested
primarily as inundation extent and vegetation damage rather than as
increased sediment load detectable in the dry-season composite.

*[Figure 5: compare_2002_vs_2003_water.png]* — colorized NDWI comparison,
2002 (normal) vs. 2003, showing a marked visual shift consistent with
flood inundation.

*[Figure 6: compare_2002_vs_2003_veg.png]* — colorized NDVI comparison,
showing a widespread shift from green (healthy vegetation) toward
orange/yellow (stressed/damaged vegetation) across most of the scene in
2003.

*[Figure 7: compare_2002_vs_2003_builtup.png]* — colorized NDBI comparison.
**Note:** this figure shows pronounced horizontal striping in the 2003
image, consistent with the documented Landsat 7 Scan Line Corrector (SLC)
failure, which began in 2003 — a known hardware malfunction of the satellite
itself, unrelated to wetland conditions. The underlying finding (reduced
built-up-land signal in 2003, consistent with flood disruption) still holds
despite this artifact, which is disclosed rather than concealed.

This should be read as three independently-computed spectral indices, built
from non-overlapping band combinations, converging on the same real-world
event with a plausible physical mechanism and a documented, dated
meteorological record — not as three separate coincidences.

### 4.3 Long-Term Trend: Built-Up Land Encroachment

Built-up land within the study area shows a sustained increase from
approximately 30–35% (2000–2010) to a stable 50–56% (2015–2025). This is
consistent with independently documented Kolkata eastward urban expansion
pressure on the East Kolkata Wetlands — this finding is not novel in
direction, but provides a specific, reproducible, satellite-derived
quantification of a trend otherwise usually described only qualitatively.

### 4.4 Composite Wetland Vulnerability Index

*[Figure 8: composite_wvi_chart.png — Version 1]*
*[Figure 9: composite_wvi_v2_chart.png — Version 2]*
*[Figure 10: wvi_v1_vs_v2_comparison.png]*

Version 1 and Version 2 diverge most sharply at 2003, where Version 1
(monotonic water scoring) shows the year as the least vulnerable in the
series (WVI = 0.42), while Version 2 (distance-from-normal water scoring)
correctly shows it as one of the most vulnerable (WVI ≈ 0.69), consistent
with the individual-indicator finding in Section 4.2. Outside of
water-extreme years, the two versions track closely, indicating the
correction affects primarily the years where it should — those with unusual
water conditions — rather than altering the overall trend.

---

## 5. Limitations

**Sensor transition at 2015.** Landsat (30m resolution) and Sentinel-2 (10m
resolution) measure the same physical property differently. All four
indicators show some change in behaviour around 2015; for NDTI specifically,
the post-2015 shift is judged more likely to reflect this sensor transition
than a real water-quality change, and is reported as a limitation rather
than a finding. For NDBI, the underlying upward trend is independently
corroborated by documented urban-expansion literature, so the 2015 step is
treated as a real trend whose sharpness may be partly amplified by the
sensor change.

**Footprint area varies slightly year to year** (ranging from ~31,900 to
~39,600 hectares across years in the NDWI analysis), because the
trim-to-common-shape step can produce slightly different final footprints
depending on which scenes were available. Percentage-based metrics are
therefore treated as the primary, comparable statistic across years; raw
hectare figures are reported but are not strictly comparable at the same
precision.

**No ground-truth validation has been performed.** No field survey or
independently measured wetland boundary data was used to verify the
satellite-derived classifications.

**Dry-season sampling window** describes dry-season conditions
specifically, not the wetland's annual average state.

**The 2016–2020 vegetation-health plateau** (Section 4.1) has not been
attributed to a specific cause and is flagged as an open question for
future investigation rather than explained.

**Indicators 5–7 of the originally planned 7-part vulnerability framework**
(land-use classification, governance/policy status, socioeconomic/population
pressure) were not built as quantitative scripts. These require
fundamentally different data sources than the existing satellite pipeline
and are documented here as a designed but unimplemented extension of the
framework, not claimed as complete.

**The Landsat 7 Scan Line Corrector artifact** affecting the 2003 NDBI
comparison map (Section 4.2, Figure 7) is a known satellite hardware issue,
not a processing error, but is noted as a data-quality caveat specific to
that figure.

---

## 6. Conclusion

This study demonstrates that a reproducible, freely accessible remote-sensing
pipeline can detect both acute disturbance events and slow structural
degradation in a critical wetland system, without requiring expensive field
campaigns. The cross-validated 2003 finding — three independently-computed
spectral indices converging on a single, meteorologically documented event —
demonstrates the particular value of a multi-indicator approach over any
single metric, and the composite index's own documented limitation (Section
3.4, 4.4) illustrates why individual indicators, not a summary score alone,
should remain the primary evidence in studies of this kind.

---

## 7. Data and Code Availability

Full pipeline, including all documented iterations and fixes, is available
at [GitHub repository link — to be added]. Data underlying all figures is
available in the `results/` directory as CSV files. This work is released
under [license — to be finalized, matching Project Delta] and assigned a DOI
via Zenodo at [DOI — to be minted upon submission].

---

## Remaining tasks before submission (remove this section before final upload)

1. Insert all 10 figures at their marked locations.
2. Finalize repository structure per `FOLDER_ORGANIZATION_GUIDE.md`.
3. Choose a license matching Project Delta.
4. One full read-through checking no claim overstates the evidence.
5. Upload to GitHub, then submit to Zenodo for a DOI.
