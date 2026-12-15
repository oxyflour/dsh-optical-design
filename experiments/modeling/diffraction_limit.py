import math
na=0.5/1.85
for wl in (0.486,0.55,0.588,0.656):
    fc=2*na/(wl*1e-3)
    nu=125/fc
    mtf=(2/math.pi)*(math.acos(nu)-nu*math.sqrt(1-nu*nu))
    print(wl, "fc_lp_mm", round(fc,2), "nu", round(nu,5), "MTF125", round(mtf,5))
