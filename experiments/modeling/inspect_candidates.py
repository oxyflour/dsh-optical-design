import json, glob, os
files = [
 r"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json",
 r"experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json",
 r"experiments/us-patent/candidates/us11635587-ex3-field08-seed.json",
 r"experiments/us-patent/candidates/ex3-field08-bfpolish.json",
 r"experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json",
]
for f in files:
    d=json.load(open(f))
    print("\n", f)
    print(" name:", d.get("name"))
    print(" stop_surface:", d.get("stop_surface"), "epd:", d.get("epd_mm"), "fov:", d.get("fov_deg"), "ih:", d.get("image_height_mm"))
    print(" semis:", [round(s["semi_diameter_mm"],4) for s in d["surfaces"]])
    print(" n_surfaces:", len(d["surfaces"]), "ttl:", round(sum(s["thickness_mm"] for s in d["surfaces"]),4))
