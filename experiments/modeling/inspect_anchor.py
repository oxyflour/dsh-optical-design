import json
p=r"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"
d=json.load(open(p))
print("keys", list(d.keys()))
print("stop_surface", d.get("stop_surface"), "epd", d.get("epd_mm"), "fov", d.get("fov_deg"), "ih", d.get("image_height_mm"))
print("name", d.get("name"))
print("source", d.get("source"))
for s in d["surfaces"]:
    print(s["id"], "curv", round(s["curvature"],5), "sd", round(s["semi_diameter_mm"],4), "t", round(s["thickness_mm"],4), "mat", s["material_after"] if s["material_after"]=="AIR" else s["material_after"]["nd"])
