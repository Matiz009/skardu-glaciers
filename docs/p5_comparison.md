# Phase 5: comparison with three published studies

All three were opened and read in full on 2026-12-30 (body text; for the third also the
supplement). Our same-period numbers: `outputs/p5_same_period.csv` (`src/p5_same_period.py`).
Our errors are 95 %. Errors in study 3 are 68 %; studies 1 and 2 do not state the level.

## 1. Ali et al. 2023, Shigar Basin 1973-2020 (doi.org/10.1007/s11356-023-27648-0)

- Their result: 187 glaciers larger than 1 km2 lost 40.01 +/- 6.40 km2 (-1.43 %) in 1973-2020;
  -2.372 km2/yr in 1990-2000, -0.52 in 2000-2010, +0.57 in 2010-2020. The 4 glaciers over
  80 km2 lost only 2.52 km2 together. No separate change is printed for Baltoro or Biafo, but
  their Fig. 4 shows Baltoro's front almost unchanged 1979-2020 and Biafo's slightly back.
- Ours: Baltoro no detectable change; Biafo -0.67 +/- 0.47 km2 and -264 +/- 42 m, 1991-2026.
- Agreement: large glaciers changed little; the pattern at both fronts is the same.
- Difference: they report basin-wide growth in 2010-2020. We see none on either trunk
  (Biafo's front retreated 111 +/- 42 m). Their total is dominated by other, mostly smaller
  glaciers, so the two results do not contradict each other.
- Caution: the +5.68 km2 gain is far smaller than their own error for one date (63-86 km2).
  Their +/- 2 km2 on the change does not follow from those errors in the text.
- Climate: they find warming of 0.045 C/yr (annual mean, 1973-2018) and less precipitation,
  the same directions as ours. They join ERA5-Land (to 1995) to one station (from 1995),
  which can itself create a step in the record.

## 2. Yu et al. 2026, Karakoram mass balance 2000-2024 (doi.org/10.1371/journal.pone.0358980, PMC13652199)

- Their result, whole Karakoram, ICESat-2 and NASADEM: -0.0386 +/- 0.0032 m w.e./yr in
  2000-2024 and -0.257 +/- 0.074 in 2019-2024. The anomaly "weakened substantially" after 2020.
- Ours, same data types, two glaciers: near zero for 2000 to 2019-21; to August 2024
  Baltoro -0.37 +/- 0.09 and Biafo -0.35 +/- 0.13 m w.e./yr. To September 2026: -0.50 and -0.60.
- Agreement: near balance first, clear loss since about 2019. The intervals overlap when the
  same end date is used. Both glaciers lie in their basin 0 (Shigar); its 2019-2024 value is
  given only as a map colour, which we read as about -0.25 (printed error +/- 0.162).
- Why ours is larger to 2026: 2024-2026 added strong thinning.
- Difference: they report rising precipitation (1.7 cm/yr) in 2000-2024. ERA5-Land over our
  two glaciers shows no detectable change in yearly precipitation for those years. The area is
  different. Their summer increase (2.18 cm/yr) is larger than their yearly one, which would
  need drier other seasons; the paper does not explain it.
- Not independent: same satellite and same 2000 elevation model, so shared errors would not show.

## 3. Mandal et al. 2026, four large glaciers incl. Baltoro (doi.org/10.1007/s10113-026-02563-5)

- Their result for the whole of Baltoro, from ASTER stereo images: -0.22 +/- 0.04 m w.e./yr
  (Aug 2012 to Oct 2016), -0.48 +/- 0.06 (Oct 2016 to Oct 2021), -0.42 +/- 0.05 (2012-2021).
  Thinning spread up-glacier. Dates are from their Table A1; the main text says "2009-2015".
- Ours: -0.50 +/- 0.09 m w.e./yr (Nov 2018 to Sep 2026), trunk between 4000 and 6000 m.
- Agreement: loss got faster, and it reaches high ice. This is the most independent check,
  because it uses a different sensor. The near-equal rates are partly luck: the years and the
  area differ.
- Difference: their loss already starts by 2012-2016. Our Period A average (2000 to 2019-21) is
  near zero, so it would hide gain before 2012 and loss after it. Our data cannot date the
  change more closely.
- Caution: their printed height changes do not reproduce their rates. With their dates and
  density we get about -0.17, -0.40 and -0.30 instead of -0.22, -0.48 and -0.42. The direction
  is unaffected; the size of their loss is uncertain by about a third.
- Climate: they also find Baltoro's summer warming not statistically significant and winter
  precipitation falling recently.

## What this changes in our report

1. State that Period B depends on its end date: about -0.35 to -0.37 m w.e./yr to 2024, but
   -0.50 to -0.60 to 2026. The loss is still faster than Period A with the 2024 end date
   (difference about -0.30 +/- 0.16 at Baltoro and -0.36 +/- 0.18 at Biafo, errors simply combined).
2. Say the change began some time in the 2010s or later, not "in 2018".
3. The wording "the anomaly is weakening at these two glaciers" has published support.
   "Has ended" does not: the record is short.
