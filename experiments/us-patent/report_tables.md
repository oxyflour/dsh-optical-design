### A. Source and scaled first-order parameters

| Ex | source f | source Fno | source HFOV | source IH | source TTL | scale s | scaled f | target Fno | target EPD | scaled native IH | scaled native HFOV | adapted TTL | min gap | focus offset |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5.99 | 1.85 | 42.5 | 5.6 | 6.64 | 0.921536 | 5.5238 | 1.8513 | 2.9838 | 5.161 | 42.5 | 6.1152 | 0.0344 | -0.01839 |
| 2 | 6.0 | 1.85 | 42.5 | 5.6 | 6.73 | 0.920000 | 5.5268 | 1.8523 | 2.9838 | 5.152 | 42.5 | 6.1952 | 0.0625 | -0.01787 |
| 3 | 6.0 | 1.85 | 42.5 | 5.6 | 6.73 | 0.920000 | 5.5278 | 1.8526 | 2.9838 | 5.152 | 42.5 | 6.1960 | 0.0649 | -0.01854 |
| 4 | 3.9 | 1.55 | 38.4 | 3.15 | 4.94 | 1.415385 | 5.5287 | 1.8529 | 2.9838 | 4.458 | 38.4 | 6.9920 | 0.0497 | -0.02468 |
| 5 | 4.03 | 1.6 | 37.6 | 3.15 | 4.98 | 1.369727 | 5.5212 | 1.8504 | 2.9838 | 4.315 | 37.6 | 6.8270 | 0.0411 | 0.00144 |
| 6 | 3.91 | 1.55 | 38.4 | 3.15 | 4.89 | 1.411765 | 5.5267 | 1.8523 | 2.9838 | 4.447 | 38.4 | 6.9050 | 0.0438 | 0.00263 |

Stop printed d (object side of L1, magnitude) and scaled offset: 
| Ex | printed d (mm) | scaled offset (mm) | last surface to image (mm, filter air-equivalent) |
|---|---|---|---|
| 1 | -0.746 | 0.6875 | 0.9283 |
| 2 | -0.7346 | 0.6758 | 0.9308 |
| 3 | -0.7649 | 0.7037 | 0.9421 |
| 4 | -0.407 | 0.5761 | 1.2931 |
| 5 | -0.43 | 0.5890 | 1.2039 |
| 6 | -0.431 | 0.6085 | 1.2814 |

### B. Scaled prescription (on-axis scheme; R=1/c, 0=flat)


**Example 1** (scale 0.921536; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.8615 | 0.8227 | 1.544 | 55.93 | -0.18974 | -0.0434958 | 1.5665 |
| S2 | 6.3246 | 0.0558 | AIR | - | -10.049 | -0.0184662 | 1.5024 |
| S3 | 12.6899 | 0.2765 | 1.671 | 19.24 | 0 | -0.0248317 | 1.4480 |
| S4 | 5.0820 | 0.3865 | AIR | - | 0 | -0.0119443 | 1.2439 |
| S5 | 11.8038 | 0.2799 | 1.671 | 19.24 | 0 | 0.00911231 | 1.2099 |
| S6 | 10.1251 | 0.2464 | AIR | - | 0 | -0.0640984 | 1.1795 |
| S7 | 40.4153 | 0.3419 | 1.544 | 55.93 | 0 | 0.0137577 | 1.1112 |
| S8 | -27.6387 | 0.3166 | AIR | - | 0 | 0.0483213 | 1.0633 |
| S9 | 0.0000 | 0.3809 | 1.614 | 25.59 | 0 | 0.0789697 | 0.9568 |
| S10 | 0.0000 | 0.4437 | AIR | - | 0 | 0.0535555 | 0.8923 |
| S11 | 7.4069 | 0.4752 | 1.535 | 55.69 | 0 | 0.0503993 | 0.7481 |
| S12 | -10.3385 | 0.5709 | AIR | - | 0 | 0.0484293 | 0.6489 |
| S13 | -16.7739 | 0.5900 | 1.535 | 55.69 | 0 | -0.139905 | 0.4201 |
| S14 | 2.2848 | 0.9283 | AIR | - | -10.733 | -0.0695578 | 0.2821 |

**Example 2** (scale 0.920000; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.9312 | 0.8286 | 1.544 | 55.86 | 0 | -0.011121 | 1.5665 |
| S2 | 7.1347 | 0.0807 | AIR | - | 0 | -0.0271712 | 1.4879 |
| S3 | 13.1312 | 0.2760 | 1.671 | 19.24 | 0 | -0.0307501 | 1.4315 |
| S4 | 5.1562 | 0.4261 | AIR | - | 0 | 0.000870234 | 1.2402 |
| S5 | 15.8537 | 0.2782 | 1.671 | 19.24 | 0 | -0.0436861 | 1.1891 |
| S6 | 13.4774 | 0.3005 | AIR | - | 0 | -0.0404564 | 1.1674 |
| S7 | -14.0631 | 0.4742 | 1.544 | 55.86 | 0 | 0.029234 | 1.0970 |
| S8 | -5.1613 | 0.1905 | AIR | - | 0 | 0.124066 | 1.0552 |
| S9 | -7.1235 | 0.3220 | 1.614 | 25.58 | 0 | 0.151685 | 0.9759 |
| S10 | -12.2789 | 0.4349 | AIR | - | 15.756 | 0.0480631 | 0.9346 |
| S11 | 3.9889 | 0.4541 | 1.535 | 55.66 | 0 | 0.00928597 | 0.7637 |
| S12 | 24.2257 | 0.7492 | AIR | - | 0 | 0.0434744 | 0.6579 |
| S13 | -42.5669 | 0.4494 | 1.535 | 55.66 | 0 | -0.156957 | 0.3787 |
| S14 | 2.2196 | 0.9308 | AIR | - | -12.347 | -0.0738398 | 0.2733 |

**Example 3** (scale 0.920000; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.9082 | 0.8329 | 1.544 | 55.86 | 0 | -0.0117515 | 1.5665 |
| S2 | 6.2910 | 0.0776 | AIR | - | 0 | -0.024855 | 1.4788 |
| S3 | 8.7244 | 0.2760 | 1.671 | 19.24 | 0 | -0.0387577 | 1.4233 |
| S4 | 4.4658 | 0.4193 | AIR | - | 0 | -0.00489456 | 1.2312 |
| S5 | 12.5356 | 0.2823 | 1.671 | 19.24 | 0 | -0.0359632 | 1.1837 |
| S6 | 11.4218 | 0.2740 | AIR | - | 0 | -0.0387099 | 1.1575 |
| S7 | -22.4557 | 0.4314 | 1.544 | 55.86 | 0 | 0.0387733 | 1.0888 |
| S8 | -6.0519 | 0.1913 | AIR | - | 0 | 0.126043 | 1.0413 |
| S9 | -8.2930 | 0.3674 | 1.671 | 19.24 | 0 | 0.140565 | 0.9635 |
| S10 | -14.6332 | 0.4366 | AIR | - | 16.4 | 0.0594953 | 0.9137 |
| S11 | 4.5813 | 0.4652 | 1.535 | 55.66 | 0 | 0.0399594 | 0.7504 |
| S12 | 75.0051 | 0.6019 | AIR | - | 0 | 0.0555289 | 0.6420 |
| S13 | -58.6976 | 0.5980 | 1.535 | 55.66 | 0 | -0.140144 | 0.4143 |
| S14 | 2.1897 | 0.9421 | AIR | - | -10.9 | -0.0598805 | 0.2739 |

**Example 4** (scale 1.415385; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.6354 | 0.9782 | 1.544 | 55.86 | 0 | -0.00101556 | 1.5665 |
| S2 | 8.4559 | 0.0497 | AIR | - | 0 | -0.0319663 | 1.4429 |
| S3 | 6.1643 | 0.3114 | 1.661 | 20.37 | 3.5799 | -0.0309814 | 1.4079 |
| S4 | 5.0477 | 0.5860 | AIR | - | -1.4339 | 0.00779006 | 1.3111 |
| S5 | 20.6209 | 0.3255 | 1.671 | 19.24 | 0 | 0.00570091 | 1.1892 |
| S6 | 15.9374 | 0.1410 | AIR | - | 0 | 0.028553 | 1.1543 |
| S7 | 26.5269 | 0.6167 | 1.535 | 55.66 | 0 | -5.20356e-05 | 1.1337 |
| S8 | 24.5971 | 0.3241 | AIR | - | 0 | -0.0470133 | 1.0696 |
| S9 | 6.1739 | 0.3739 | 1.614 | 25.58 | 0 | -0.0694772 | 0.9777 |
| S10 | 3.6777 | 0.1548 | AIR | - | 0 | -0.106225 | 0.9130 |
| S11 | 3.3271 | 0.7915 | 1.535 | 55.66 | -9.5 | 0.0177462 | 0.8692 |
| S12 | -4.1284 | 0.4383 | AIR | - | -6.5 | 0.0786137 | 0.7228 |
| S13 | 15.5692 | 0.6078 | 1.535 | 55.66 | 0 | -0.0950265 | 0.5258 |
| S14 | 1.7629 | 1.2931 | AIR | - | -5.9964 | -0.0520798 | 0.3656 |

**Example 5** (scale 1.369727; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.5432 | 0.9866 | 1.544 | 55.86 | 0 | 0.000713625 | 1.5665 |
| S2 | 9.3765 | 0.0411 | AIR | - | 0 | -0.0339801 | 1.4422 |
| S3 | 6.4502 | 0.3013 | 1.661 | 20.37 | 4.9176 | -0.0326558 | 1.4060 |
| S4 | 4.9517 | 0.6510 | AIR | - | -0.71347 | 0.00927449 | 1.3024 |
| S5 | -20.5459 | 0.3013 | 1.614 | 25.58 | 0 | 0.0176436 | 1.1702 |
| S6 | -36.9826 | 0.0441 | AIR | - | 0 | 0.0490678 | 1.1433 |
| S7 | 15.8243 | 0.5599 | 1.535 | 55.66 | 0 | 0.00405268 | 1.1308 |
| S8 | 19.3163 | 0.3963 | AIR | - | 0 | -0.0495161 | 1.0692 |
| S9 | 6.8552 | 0.3796 | 1.614 | 25.58 | 0 | -0.0694412 | 0.9590 |
| S10 | 3.3512 | 0.1326 | AIR | - | 0 | -0.117478 | 0.8901 |
| S11 | 3.0937 | 0.7513 | 1.535 | 55.66 | -8.0236 | 0.0183374 | 0.8521 |
| S12 | -4.2482 | 0.4960 | AIR | - | -4.1976 | 0.088404 | 0.7130 |
| S13 | 17.6669 | 0.5820 | 1.535 | 55.66 | 0 | -0.105486 | 0.4947 |
| S14 | 1.7772 | 1.2039 | AIR | - | -6.2352 | -0.0578142 | 0.3426 |

**Example 6** (scale 1.411765; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.6208 | 0.9867 | 1.544 | 55.86 | 0 | -0.000616731 | 1.5665 |
| S2 | 8.3873 | 0.0438 | AIR | - | 0 | -0.032484 | 1.4401 |
| S3 | 6.0472 | 0.3174 | 1.661 | 20.37 | 3.8519 | -0.0305946 | 1.4060 |
| S4 | 4.9244 | 0.5506 | AIR | - | -1.4371 | 0.00786908 | 1.3064 |
| S5 | 23.4007 | 0.3568 | 1.671 | 19.24 | 0 | 0.00563712 | 1.1940 |
| S6 | 11.9384 | 0.0994 | AIR | - | 0 | 0.0281636 | 1.1542 |
| S7 | 14.3684 | 0.6877 | 1.535 | 55.66 | 0 | 0.00281662 | 1.1409 |
| S8 | 13.4335 | 0.2670 | AIR | - | 0 | -0.0481701 | 1.0665 |
| S9 | 4.2353 | 0.3723 | 1.614 | 25.58 | 0 | -0.0746666 | 0.9895 |
| S10 | 4.3765 | 0.3131 | AIR | - | 0 | -0.0944544 | 0.9256 |
| S11 | 3.8293 | 0.6452 | 1.535 | 55.66 | -5.6396 | 0.0147048 | 0.8339 |
| S12 | -5.5199 | 0.4444 | AIR | - | -12.458 | 0.078388 | 0.7038 |
| S13 | 21.1765 | 0.5394 | 1.535 | 55.66 | 0 | -0.0931398 | 0.5093 |
| S14 | 1.8367 | 1.2814 | AIR | - | -6.2765 | -0.0524408 | 0.3660 |

### C. Baseline (on-axis CAs) and traceable-field results

On-axis CAs = 1.05× on-axis marginal height. MTF is monochromatic SampledMTF at 125 lp/mm, 587.6 nm, pupil_grid 32.
| Ex | on-axis RMS (um) | on-axis MTF sag/tan | 0.3 field MTF (field08) sag/tan | 0.5 field MTF (field08) sag/tan | 0.8 field MTF (field08) sag/tan | 0.8 field transmission (field08) |
|---|---|---|---|---|---|---|
| 1 | 1.69 | 0.688/0.688 | 0.023/0.037 | 0.044/0.006 | 0.012/0.032 | 0.004 |
| 2 | 0.83 | 0.767/0.767 | 0.042/0.014 | 0.008/0.011 | ERR | 0.002 |
| 3 | 0.64 | 0.787/0.787 | 0.036/0.044 | 0.111/0.024 | 0.038/0.045 | 0.000 |
| 4 | 1.13 | 0.706/0.706 | 0.474/0.397 | 0.251/0.171 | 0.035/0.153 | 0.218 |
| 5 | 1.64 | 0.600/0.600 | 0.299/0.300 | 0.081/0.062 | 0.031/0.053 | 0.175 |
| 6 | 1.89 | 0.489/0.489 | 0.305/0.353 | 0.207/0.162 | 0.089/0.007 | 0.393 |

Engine analyze (optiland, default settings 587.6 nm, pitch 1.0, pupil_grid 32):
| Ex | reuses seed? | first-order EFL | F-number | TTL | geometry valid | engine spot | engine MTF | error |
|---|---|---|---|---|---|---|---|---|
| 1 | - | 5.5238 | 1.8513 | 6.1152 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 2 | - | 5.5268 | 1.8523 | 6.1952 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 3 | - | 5.5278 | 1.8526 | 6.1960 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 4 | - | 5.5287 | 1.8529 | 6.9920 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 5 | - | 5.5212 | 1.8504 | 6.8270 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 6 | - | 5.5267 | 1.8523 | 6.9050 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |

### D. Field-1.0 chief-ray failure diagnosis (field08 scheme)

| Ex | mechanism | surface | chief height / CA at last finite surface (onaxis CA) | detail |
|---|---|---|---|---|
| 1 | TIR at glass->air surface | S8 | 1.80× (y=1.917, CA=1.063) | y=1.9166 mm, incidence 44.11° > critical 40.37° (nd=1.544) |
| 2 | asphere intersection failure in air after previous surface | S10→S11 | 2.59× (y=2.420, CA=0.935) | air ray angle 48.51° after S10; estimated r at S11 = 2.911 mm, sag≈-0.633 mm (asphere extrapolation) |
| 3 | asphere intersection failure in air after previous surface | S10→S11 | 2.75× (y=2.508, CA=0.914) | air ray angle 57.88° after S10; estimated r at S11 = 3.204 mm, sag≈1.699 mm (asphere extrapolation) |
| 4 | asphere intersection failure in air after previous surface | S8→S9 | 1.82× (y=1.944, CA=1.070) | air ray angle 68.94° after S8; estimated r at S9 = 2.786 mm, sag≈-65.184 mm (asphere extrapolation) |
| 5 | TIR at glass->air surface | S10 | 3.05× (y=2.714, CA=0.890) | y=2.7142 mm, incidence 75.29° > critical 38.29° (nd=1.614) |
| 6 | asphere intersection failure in air after previous surface | S8→S9 | 1.84× (y=1.958, CA=1.067) | air ray angle 60.40° after S8; estimated r at S9 = 2.428 mm, sag≈-0.47 mm (asphere extrapolation) |

### E. Optimization attempts

| attempt | variables | budget | merit initial → best | resulting on-axis MTF | note |
|---|---|---|---|---|---|
| Ex3 field08 first-order curvature polish | S1,3,5,7,9,11,13 curvature ±0.08 | 50 | 0.04310 → 0.04310 | 0.787 | no accepted step |
| Ex3 field08 first-order back-focus polish | S14 thickness ±0.05 | 20 | 0.04310 → 0.00874 | 0.128 | first-order merit improves, MTF collapses |

No real-ray engine optimization was possible: the engine's `optimize` mode starts by evaluating the same field-1.0 image-height term that fails for every seed. A custom real-ray optimizer was not required by the task and no candidate met the strict target.

### F. Stop / clear-aperture exploration (Ex1)

| model | surfaces | TTL | 0.3 field MTF | 0.5 field MTF | full-field chief |
|---|---|---|---|---|---|
| stop at S1/L1, on-axis CAs | 14 | 6.115 | 0.000/0.000 | 0.000/0.000 | non-finite |
| stop at S1/L1, field08 CAs | 14 | 6.115 | 0.023/0.037 | 0.044/0.006 | non-finite |
| stop window (near-air plate, 16 surfaces), field08 CAs | 16 | 6.804 | 0.046/0.023 | 0.039/0.054 | non-finite |
