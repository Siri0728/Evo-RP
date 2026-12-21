# AC EVO 0.10 Car Roster, Trims, Mods, Races, Sponsors & Official Eifel POIs

CAR_CATALOG = [
    {"id": "ferrari_purosangue", "name": "Ferrari Purosangue", "cat": "0.10 New / Super SUV", "price": 390000, "rent": 185, "cargo": "large", "seats": 4, "legal": True, "race_class": "none", "new": True, "trims": ["Base V12", "Handling Speciale", "Carbon Atelier"]},
    {"id": "lamborghini_temerario", "name": "Lamborghini Temerario", "cat": "0.10 New / Supercar", "price": 310000, "rent": 155, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": True, "trims": ["Base Hybrid V8", "Alleggerita Pack", "Alleggerita Carbon"]},
    {"id": "mercedes_amg_gt63", "name": "Mercedes-AMG GT 63 4MATIC+", "cat": "0.10 New / Grand Tourer", "price": 190000, "rent": 92, "cargo": "medium", "seats": 4, "legal": True, "race_class": "none", "new": True, "trims": ["4MATIC+ Standard", "AMG Aerodynamics", "PRO Track Edition"]},
    {"id": "mercedes_amg_a45s", "name": "Mercedes-AMG A 45 S 4MATIC+", "cat": "0.10 New / Hot Hatch", "price": 72000, "rent": 40, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": True, "trims": ["4MATIC+ Base", "AMG Aero + Night", "Street Style Edition"]},
    {"id": "mercedes_amg_g63", "name": "Mercedes-AMG G 63", "cat": "0.10 New / Off-Road SUV", "price": 192000, "rent": 94, "cargo": "large", "seats": 5, "legal": True, "race_class": "none", "new": True, "trims": ["Standard V8", "AMG Trail Package", "Manufaktur Carbon"]},
    {"id": "morgan_super_3", "name": "Morgan Super 3", "cat": "0.10 New / Three-Wheeler", "price": 55000, "rent": 32, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": True, "trims": ["Heritage Touring", "Super 3 Sport", "Malle Rally Spec"]},

    {"id": "mazda_mx5_na", "name": "Mazda MX-5 (NA)", "cat": "Roadster", "price": 11500, "rent": 11, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "mini_cooper_s_mk6", "name": "Mini John Cooper S Mk VI (1990)", "cat": "Classic Compact", "price": 14500, "rent": 13, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "vw_golf_gti_mk1", "name": "Volkswagen Golf GTI Mk1", "cat": "Classic Hot Hatch", "price": 17500, "rent": 15, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "renault_5_gt_turbo", "name": "Renault 5 GT Turbo (1990)", "cat": "Classic Hot Hatch", "price": 19500, "rent": 16, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "toyota_ae86", "name": "Toyota Sprinter Trueno AE86", "cat": "Youngtimer", "price": 26000, "rent": 20, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False, "trims": ["Factory Trueno", "Tuned Street", "Clubsport / Track"]},
    {"id": "honda_s2000", "name": "Honda S2000", "cat": "Roadster", "price": 34000, "rent": 24, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "toyota_gr86", "name": "Toyota GR86", "cat": "Sports Coupe", "price": 35000, "rent": 25, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},

    {"id": "hyundai_i30_n", "name": "Hyundai i30 N Hatchback", "cat": "Hot Hatch", "price": 36500, "rent": 26, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "alpine_a290", "name": "Alpine A290 Beta", "cat": "Electric Hot Hatch", "price": 39000, "rent": 28, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "abarth_695_biposto", "name": "Abarth 695 Biposto", "cat": "Pocket Rocket", "price": 39500, "rent": 28, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "datsun_240z", "name": "Datsun 240Z (S30)", "cat": "Classic Coupe", "price": 44000, "rent": 30, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False, "trims": ["Factory Fairlady", "Tuned G-Nose", "Clubsport / Track"]},
    {"id": "alfa_junior_veloce", "name": "Alfa Romeo Junior Elettrica Veloce", "cat": "Compact EV", "price": 48500, "rent": 32, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "vw_golf_8_gti_cs", "name": "Volkswagen Golf 8 GTI Clubsport", "cat": "Hot Hatch", "price": 48500, "rent": 32, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "vw_golf_8_r", "name": "Volkswagen Golf 8 R", "cat": "AWD Hot Hatch", "price": 54500, "rent": 35, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "alfa_75_turbo_evo", "name": "Alfa Romeo 75 1.8 Turbo Evoluzione", "cat": "Homologation Special", "price": 65000, "rent": 38, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "audi_rs3_sportback", "name": "Audi RS 3 Sportback", "cat": "AWD Hot Hatch", "price": 66000, "rent": 40, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "ford_escort_cosworth", "name": "Ford Escort RS Cosworth (1994)", "cat": "Rally Homologation", "price": 72000, "rent": 44, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "toyota_supra_rz", "name": "Toyota Supra Turbo RZ (1998)", "cat": "JDM Icon", "price": 75000, "rent": 46, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False, "trims": ["Factory RZ", "Drift Spec V2", "Clubsport / Track"]},
    {"id": "alpine_a110_s", "name": "Alpine A110 S", "cat": "Mid-Engine Sports", "price": 76000, "rent": 46, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "bmw_m2_g87", "name": "BMW M2 Coupe (G87)", "cat": "Sports Coupe", "price": 77500, "rent": 47, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "mazda_rx7_fd", "name": "Mazda RX-7 FD Spirit R", "cat": "JDM Rotary Icon", "price": 78000, "rent": 47, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "caterham_485_csr", "name": "Caterham Seven 485 CSR Final Edition", "cat": "Lightweight Track", "price": 82000, "rent": 49, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "chevy_camaro_zl1", "name": "Chevrolet Camaro ZL1 1LE", "cat": "Muscle / Track", "price": 88000, "rent": 52, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},

    {"id": "lotus_emira", "name": "Lotus Emira", "cat": "Mid-Engine Sports", "price": 98000, "rent": 56, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "lotus_exige_v6_cup", "name": "Lotus Exige V6 Cup", "cat": "Track-Focused Road", "price": 105000, "rent": 60, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "lancia_delta_evo2", "name": "Lancia Delta HF Integrale Evoluzione 2", "cat": "Rally Legend", "price": 115000, "rent": 64, "cargo": "medium", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "bmw_m3_e46_csl", "name": "BMW M3 (E46) CSL", "cat": "Collector Coupe", "price": 125000, "rent": 68, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "audi_rs6_avant", "name": "Audi RS 6 Avant", "cat": "Super Estate", "price": 136000, "rent": 74, "cargo": "large", "seats": 5, "legal": True, "race_class": "none", "new": False},
    {"id": "porsche_718_gt4_rs", "name": "Porsche 718 Cayman GT4 RS", "cat": "Track Special", "price": 162000, "rent": 84, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "bmw_m4_csl", "name": "BMW M4 CSL (G82)", "cat": "Track Special", "price": 165000, "rent": 85, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "bmw_m8_comp", "name": "BMW M8 Competition Coupe (F92)", "cat": "Grand Tourer", "price": 179000, "rent": 90, "cargo": "medium", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "alfa_giulia_gtam", "name": "Alfa Romeo Giulia GTAm", "cat": "Super Sedan", "price": 182000, "rent": 92, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "bmw_m3_e30_evo2", "name": "BMW M3 Sport Evo (E30)", "cat": "DTM Homologation", "price": 215000, "rent": 105, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "audi_r8_v10_perf", "name": "Audi R8 V10 Performance quattro", "cat": "V10 Supercar", "price": 215000, "rent": 105, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "dallara_stradale", "name": "Dallara Stradale", "cat": "Track Barchetta", "price": 230000, "rent": 112, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "porsche_992_gt3_rs", "name": "Porsche 911 (992) GT3 RS", "cat": "Track Supercar", "price": 253000, "rent": 128, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "porsche_964_turbo", "name": "Porsche 911 Turbo 3.6 (964)", "cat": "Air-Cooled Icon", "price": 260000, "rent": 130, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},

    {"id": "ferrari_296_gtb", "name": "Ferrari 296 GTB", "cat": "Hybrid Supercar", "price": 282000, "rent": 145, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "honda_nsx_r", "name": "Honda NSX-R (1992)", "cat": "JDM Supercar", "price": 285000, "rent": 145, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "lamborghini_huracan_sto", "name": "Lamborghini Huracan STO", "cat": "Track Supercar", "price": 325000, "rent": 165, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "mercedes_190e_evo2", "name": "Mercedes-Benz 190E 2.5-16 Evo II", "cat": "DTM Collector Icon", "price": 340000, "rent": 170, "cargo": "medium", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "peugeot_205_t16", "name": "Peugeot 205 T16 (1984)", "cat": "Group B Homologation", "price": 350000, "rent": 172, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "audi_sport_quattro", "name": "Audi Sport quattro (1983)", "cat": "Group B Homologation", "price": 480000, "rent": 220, "cargo": "small", "seats": 4, "legal": True, "race_class": "none", "new": False},
    {"id": "lamborghini_countach", "name": "Lamborghini Countach LP5000 QV", "cat": "Classic Supercar", "price": 650000, "rent": 285, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "ferrari_daytona_sp3", "name": "Ferrari Daytona SP3", "cat": "V12 Hypercar", "price": 2150000, "rent": 680, "cargo": "none", "seats": 2, "legal": True, "race_class": "none", "new": False},
    {"id": "ferrari_288_gto", "name": "Ferrari 288 GTO", "cat": "Group B Halo", "price": 2800000, "rent": 790, "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "new": False},

    {"id": "caterham_academy_racer", "name": "Caterham Seven Academy Racer", "cat": "Spec Cup", "price": 42000, "rent": 32, "cargo": "none", "seats": 1, "legal": False, "race_class": "spec_cup", "new": False},
    {"id": "mazda_mx5_nd_cup", "name": "Mazda MX-5 ND Cup", "cat": "Spec Cup", "price": 68000, "rent": 46, "cargo": "none", "seats": 1, "legal": False, "race_class": "spec_cup", "new": False},
    {"id": "bmw_m2_cs_racing", "name": "BMW M2 CS Racing", "cat": "GT4 / TCR", "price": 115000, "rent": 75, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt4_tcr", "new": False},
    {"id": "ktm_xbow_gt4", "name": "KTM X-Bow GT4", "cat": "GT4 / TCR", "price": 195000, "rent": 115, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt4_tcr", "new": False},
    {"id": "alfa_giulia_sprint_gta", "name": "Alfa Romeo Giulia Sprint GTA (1965)", "cat": "Spec Cup", "price": 220000, "rent": 122, "cargo": "none", "seats": 1, "legal": False, "race_class": "spec_cup", "new": False},
    {"id": "audi_r8_lms_gt4", "name": "Audi R8 LMS GT4 EVO", "cat": "GT4 / TCR", "price": 225000, "rent": 126, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt4_tcr", "new": False},
    {"id": "porsche_718_gt4_cs", "name": "Porsche 718 Cayman GT4 Clubsport", "cat": "GT4 / TCR", "price": 235000, "rent": 132, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt4_tcr", "new": False},
    {"id": "dallara_exp", "name": "Dallara EXP", "cat": "Cup / GT2", "price": 270000, "rent": 148, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "porsche_992_gt3_cup", "name": "Porsche 911 GT3 Cup (992)", "cat": "Cup / GT2", "price": 285000, "rent": 155, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "ferrari_488_challenge", "name": "Ferrari 488 Challenge EVO", "cat": "Cup / GT2", "price": 310000, "rent": 170, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "lambo_huracan_st_evo2", "name": "Lamborghini Huracan Super Trofeo EVO2", "cat": "Cup / GT2", "price": 320000, "rent": 175, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "ktm_xbow_gt2", "name": "KTM X-Bow GT2", "cat": "Cup / GT2", "price": 355000, "rent": 192, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "maserati_gt2", "name": "Maserati GT2", "cat": "Cup / GT2", "price": 395000, "rent": 215, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "mercedes_amg_gt2", "name": "Mercedes-AMG GT2", "cat": "Cup / GT2", "price": 410000, "rent": 225, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "audi_r8_lms_gt2", "name": "Audi R8 LMS GT2", "cat": "Cup / GT2", "price": 415000, "rent": 230, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "porsche_991_gt2_rs_cs", "name": "Porsche 991 II GT2 RS Clubsport Evo", "cat": "Cup / GT2", "price": 480000, "rent": 255, "cargo": "none", "seats": 1, "legal": False, "race_class": "cup_gt2", "new": False},
    {"id": "audi_r8_lms_gt3_evo2", "name": "Audi R8 LMS GT3 EVO II", "cat": "GT3", "price": 535000, "rent": 285, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "ford_mustang_gt3", "name": "Ford Mustang GT3", "cat": "GT3", "price": 550000, "rent": 292, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "bmw_m4_gt3_evo", "name": "BMW M4 GT3 EVO", "cat": "GT3", "price": 578000, "rent": 305, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "ferrari_296_gt3", "name": "Ferrari 296 GT3", "cat": "GT3", "price": 610000, "rent": 320, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "porsche_992_gt3_r_renn", "name": "Porsche 992 GT3 R Rennsport", "cat": "GT3", "price": 950000, "rent": 440, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "porsche_935", "name": "Porsche 935 (2019)", "cat": "GT3", "price": 1150000, "rent": 510, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "ferrari_f40_lm", "name": "Ferrari F40 LM", "cat": "GT3", "price": 2200000, "rent": 750, "cargo": "none", "seats": 1, "legal": False, "race_class": "gt3", "new": False},
    {"id": "ferrari_f2004", "name": "Ferrari F2004", "cat": "Formula 1", "price": 2800000, "rent": 920, "cargo": "none", "seats": 1, "legal": False, "race_class": "f1", "new": False},
    {"id": "ferrari_sf25", "name": "Ferrari SF-25", "cat": "Formula 1", "price": 3000000, "rent": 980, "cargo": "none", "seats": 1, "legal": False, "race_class": "f1", "new": False}
]

try:
    import json as _json, os as _os
    from paths import bundle_path as _bundle_path
    _ovr_path = _bundle_path("eifel_cars_override.json")
    if _os.path.exists(_ovr_path):
        with open(_ovr_path, "r", encoding="utf-8") as _of:
            _ovr = _json.load(_of)
        if isinstance(_ovr, dict):
            for _c in CAR_CATALOG:
                if _c["id"] in _ovr and isinstance(_ovr[_c["id"]], dict):
                    _c.update(_ovr[_c["id"]])
except Exception:
    pass

CAR_BY_ID = {c["id"]: c for c in CAR_CATALOG}
import copy as _copy
DEFAULT_CAR_CATALOG = _copy.deepcopy(CAR_CATALOG)

TRIM_LEVELS = [
    {"idx": 0, "default_name": "Standard Factory Spec", "mult": 1.00, "seat_mod": 0, "tire": "eco"},
    {"idx": 1, "default_name": "Sport / Competition / Speciale", "mult": 1.18, "seat_mod": 0, "tire": "sport"},
    {"idx": 2, "default_name": "Clubsport / Weissach / Track Pack", "mult": 1.35, "seat_mod": -2, "tire": "semislick"}
]

# Career Level Milestones (Level 1 to 20 slow-burn career: Deliveries unlock before Race Licenses; Ring Coach requires the matching License)
LEVEL_MILESTONES = [
    {"level": 1,  "title": "Rookie",            "credit": 23000,  "unlocks": "National C License (free), 5k & 15k € Loans · Street Cars ≤ 40k € (Deliveries, Club Racing & Ring Coach)"},
    {"level": 4,  "title": "Courier",           "credit": 47000,  "unlocks": "Sports Car Deliveries (≤ 90k €) — preview faster cars before National B"},
    {"level": 6,  "title": "Clubman",           "credit": 63000,  "unlocks": "National B License eligible → GT4/TCR Racing & Sports/GT4 Ring Coach"},
    {"level": 8,  "title": "Ring Regular",      "credit": 79000,  "unlocks": "Nordschleife DPN License eligible & 40,000 € Bank Loan → 24h Ring & DPN Ring Coach"},
    {"level": 10, "title": "Supercar Driver",   "credit": 95000,  "unlocks": "Supercar Deliveries (≤ 250k €) — preview supercars before International A"},
    {"level": 12, "title": "Pro Racer",         "credit": 111000, "unlocks": "International A License eligible → GT3/Cup/GT2 Racing & Supercar/GT3 Ring Coach"},
    {"level": 14, "title": "Factory Transport", "credit": 127000, "unlocks": "Hypercar & Pit-to-Pit Track Race Car Deliveries (> 250k € & Race Cars)"},
    {"level": 16, "title": "Grand Prix",        "credit": 143000, "unlocks": "FIA Super License eligible → F1 Racing & Hypercar / Race Car Ring Coach (> 250k €)"},
    {"level": 20, "title": "Eifel Legend",      "credit": 200000, "unlocks": "Max 200,000 € Bank Credit Limit & +15% Career Payout Bonus on Dispatch"},
]

# Real-life DMSB / FIA inspired 5-tier racing license ladder (Nürburgring / Eifel Career)
LICENSE_ORDER = ["National C", "National B", "Nordschleife DPN", "International A", "FIA Super"]

LICENSE_CATALOG = [
    {
        "name": "National C",
        "short": "NAT C",
        "fee": 0,
        "prereq": None,
        "real_life": "DMSB National C Clubsport (~100 €/yr + basic medical & flag briefing). Entry ticket to club track events.",
        "unlocks": "Hot Hatch Heats, Roadster / MX-5 Cup, Eifel Time Attacks, Sprints & Street Ring Coach.",
        "reqs": {"min_level": 1, "min_rating": 0.0},
    },
    {
        "name": "National B",
        "short": "NAT B",
        "fee": 2500,
        "prereq": "National C",
        "real_life": "DMSB National B + Nürburgring Fahrerlehrgang racing school (~1,500–2,000 €) or 3+ clean National C finishes.",
        "unlocks": "GT4 / TCR, Sports Car Ring Coach (≤ 90k €), Club Sponsors & Customer Teams.",
        "reqs": {"min_level": 6, "min_rating": 4.2, "min_ta_or_races": (3, 2)},
    },
    {
        "name": "Nordschleife DPN",
        "short": "DPN",
        "fee": 4000,
        "prereq": "National B",
        "real_life": "DMSB Permit Nordschleife (~500–1,000 € + safety exam & clean laps). Required even for F1 champions before racing the Green Hell.",
        "unlocks": "Nürburgring 24h events (The Ring), Ring Endurance & Ring Works Team seats.",
        "reqs": {"min_level": 8, "min_rating": 4.4, "min_clean_ring_laps": 3},
    },
    {
        "name": "International A",
        "short": "INT A",
        "fee": 12000,
        "prereq": "Nordschleife DPN",
        "real_life": "FIA International Grade (~1,500 €/yr + strict FIA medical & proven national podium record).",
        "unlocks": "GT3 Sprint Cup, Mini Enduro, Supercar/GT3 Ring Coach (≤ 250k €) & Factory GT3 Seats.",
        "reqs": {"min_level": 12, "min_rating": 4.5, "min_podiums": 3, "min_ta_golds": 3},
    },
    {
        "name": "FIA Super",
        "short": "SUPER",
        "fee": 35000,
        "prereq": "International A",
        "real_life": "FIA F1 Super License (40 Super License points + 300 km F1 test + 11,000 €+ base fee; usually paid by F1 teams).",
        "unlocks": "GP EVO (Formula 1), Hypercar / Race Car Ring Coach (> 250k €) & Scuderia F1 Contracts.",
        "reqs": {"min_level": 16, "min_rating": 4.7, "min_wins": 5, "min_podiums": 10, "min_ta_platinums": 1},
    },
]

# Dynamic Scouted Sponsor Offers (4 Archetypes: Parts, Club, Works Seat, Factory Works)
SPONSOR_CATALOG = [
    # 1. Local Eifel / Parts Sponsors (triggered by Time Attacks, Ring Taxi & Clean Driving)
    {
        "id": "sp_ringspeed",
        "name": "Ring Speed Motorsport",
        "archetype": "parts",
        "archetype_label": "EIFEL PARTS",
        "tier": 1,
        "duration": 6,
        "req": {"min_rating": 4.5, "any_of": {"clean_ta": 2, "clean_good_races": 1}},
        "perks": {"repair_disc": 0.50, "ta_ring_bonus": 0.15, "license_disc": 0.0, "free_tf": False, "race_dmg_disc": 0.25, "podium_bonus": 0, "win_bonus": 0, "retainer": 0, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "max_dmg", "max_at_fault_dmg": 15.0, "label": "Keep single at-fault crash under 15% damage"},
        "completion_bonus": 900,
        "pitch": "Meuspath specialists impressed by your Eifel pace. Cuts workshop repairs in half & boosts TA/Ring pay.",
    },
    {
        "id": "sp_bilstein_dyn",
        "name": "BILSTEIN Eifel Performance",
        "archetype": "parts",
        "archetype_label": "EIFEL PARTS",
        "tier": 2,
        "duration": 7,
        "req": {"min_rating": 4.5, "any_of": {"ta_silvers": 3, "clean_good_races": 2}},
        "perks": {"repair_disc": 0.65, "ta_ring_bonus": 0.20, "license_disc": 0.25, "free_tf": False, "race_dmg_disc": 0.35, "podium_bonus": 400, "win_bonus": 600, "retainer": 0, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "max_dmg", "max_at_fault_dmg": 12.0, "label": "Avoid any at-fault crash >= 12% damage"},
        "completion_bonus": 1500,
        "pitch": "Suspension partner backing consistent Nordschleife & Eifel drivers with major service discounts.",
    },
    {
        "id": "sp_ravenol_dyn",
        "name": "RAVENOL Motorsport Oils",
        "archetype": "parts",
        "archetype_label": "EIFEL PARTS",
        "tier": 3,
        "duration": 8,
        "req": {"min_rating": 4.5, "any_of": {"ta_golds": 2, "clean_good_races": 4}},
        "perks": {"repair_disc": 0.80, "ta_ring_bonus": 0.25, "license_disc": 0.25, "free_tf": True, "race_dmg_disc": 0.50, "podium_bonus": 700, "win_bonus": 1000, "retainer": 0, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "max_dmg", "max_at_fault_dmg": 10.0, "label": "Stay clean — no at-fault crash >= 10%"},
        "completion_bonus": 2200,
        "pitch": "Official Nürburgring lubricant partner. Covers 80% of repairs, free TF laps & +25% TA/Ring payouts.",
    },
    # 2. Motorsport Club / Tyre Sponsors (license subsidies, free TF tickets, podium bonuses)
    {
        "id": "sp_adac_club",
        "name": "ADAC Eifel Motorsport Club",
        "archetype": "club",
        "archetype_label": "MOTORSPORT CLUB",
        "tier": 2,
        "duration": 5,
        "req": {"min_rating": 4.5, "any_of": {"clean_good_races": 2, "ta_silvers": 3}},
        "perks": {"repair_disc": 0.30, "ta_ring_bonus": 0.10, "license_disc": 0.50, "free_tf": True, "race_dmg_disc": 0.40, "podium_bonus": 900, "win_bonus": 1400, "retainer": 250, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "race_top_half", "target": 2, "label": "Finish Top Half in at least 2 races during contract"},
        "completion_bonus": 1800,
        "pitch": "German club backing rising talents: 50% off License Exam fees, free TF laps & podium bonuses.",
    },
    {
        "id": "sp_brembo_dyn",
        "name": "BREMBO Racing Support",
        "archetype": "club",
        "archetype_label": "MOTORSPORT CLUB",
        "tier": 3,
        "duration": 6,
        "req": {"min_rating": 4.5, "min_license": "National B", "any_of": {"ta_golds": 2, "podiums": 2, "clean_good_races": 4}},
        "perks": {"repair_disc": 0.45, "ta_ring_bonus": 0.12, "license_disc": 0.50, "free_tf": True, "race_dmg_disc": 0.55, "podium_bonus": 1600, "win_bonus": 2400, "retainer": 500, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "race_top_half", "target": 2, "label": "Finish Top Half in at least 2 races"},
        "completion_bonus": 2800,
        "pitch": "Pro brake engineering partner: 50% off DPN/FIA licenses, free TF laps & hefty podium bonuses.",
    },
    {
        "id": "sp_pirelli_dyn",
        "name": "PIRELLI P Zero Motorsport",
        "archetype": "club",
        "archetype_label": "MOTORSPORT CLUB",
        "tier": 4,
        "duration": 6,
        "req": {"min_rating": 4.6, "min_license": "Nordschleife DPN", "any_of": {"podiums": 4, "ta_golds": 4}},
        "perks": {"repair_disc": 0.50, "ta_ring_bonus": 0.15, "license_disc": 0.75, "free_tf": True, "race_dmg_disc": 0.65, "podium_bonus": 2400, "win_bonus": 3500, "retainer": 800, "driver_split": 1.0},
        "loaner_cars": [],
        "clause": {"type": "race_podium", "target": 2, "label": "Score at least 2 Podiums during contract"},
        "completion_bonus": 4200,
        "pitch": "Official GT tyre supplier: 75% off FIA licenses, free TF laps & major championship podium bonuses.",
    },
    # 3. Privateer Race Teams — Works Seats (FREE loaner race cars for acevo.gg races, 60/40 purse split!)
    {
        "id": "sp_mazda_cup_team",
        "name": "Eifel Roadster Cup Team",
        "archetype": "works",
        "archetype_label": "WORKS SEAT",
        "tier": 2,
        "duration": 5,
        "req": {"min_rating": 4.5, "any_of": {"clean_good_races": 2, "ta_silvers": 3}},
        "perks": {"repair_disc": 0.35, "ta_ring_bonus": 0.0, "license_disc": 0.50, "free_tf": False, "race_dmg_disc": 0.75, "podium_bonus": 500, "win_bonus": 900, "retainer": 200, "driver_split": 0.60},
        "loaner_cars": ["mazda_mx5_nd_cup", "mercedes_amg_a45s"],
        "clause": {"type": "race_top_half", "target": 2, "label": "2+ Top Half finishes (Team takes 40% cut on loaner cars)"},
        "completion_bonus": 1600,
        "pitch": "Customer team offering a race seat in MX-5 ND Cup & A45 S for acevo.gg races + 50% off Nat B license!",
    },
    {
        "id": "sp_black_falcon",
        "name": "Black Falcon Customer Team",
        "archetype": "works",
        "archetype_label": "WORKS SEAT",
        "tier": 3,
        "duration": 6,
        "req": {"min_rating": 4.5, "min_license": "National B", "any_of": {"ta_golds": 2, "podiums": 2, "clean_good_races": 4}},
        "perks": {"repair_disc": 0.50, "ta_ring_bonus": 0.10, "license_disc": 0.50, "free_tf": True, "race_dmg_disc": 0.75, "podium_bonus": 1000, "win_bonus": 1800, "retainer": 450, "driver_split": 0.60},
        "loaner_cars": ["mercedes_amg_a45s", "ferrari_purosangue", "bmw_m2_cs_racing", "porsche_718_gt4_cs"],
        "clause": {"type": "race_top_half", "target": 2, "label": "2+ Top Half finishes (60% driver purse on loaner cars)"},
        "completion_bonus": 3000,
        "pitch": "Meuspath powerhouse loaning you A45 S, Purosangue & GT4 cars for acevo.gg races + 50% off DPN/Int A!",
    },
    {
        "id": "sp_manthey_gt3",
        "name": "Manthey Racing GT3 Seat",
        "archetype": "works",
        "archetype_label": "WORKS SEAT",
        "tier": 4,
        "duration": 6,
        "req": {"min_rating": 4.6, "min_license": "Nordschleife DPN", "any_of": {"podiums": 4, "ta_golds": 4}},
        "perks": {"repair_disc": 0.60, "ta_ring_bonus": 0.15, "license_disc": 1.00, "free_tf": True, "race_dmg_disc": 0.80, "podium_bonus": 1800, "win_bonus": 3000, "retainer": 900, "driver_split": 0.60},
        "loaner_cars": ["porsche_992_gt3_r_renn", "porsche_992_gt3_cup", "ferrari_purosangue"],
        "clause": {"type": "race_podium", "target": 2, "label": "Score 2+ Podiums (100% Int. A fee waived · 60% split on loaner)"},
        "completion_bonus": 5500,
        "pitch": "Legendary Grello squad: free Porsche GT3 R race seat for acevo.gg + 100% License fee coverage!",
    },
    {
        "id": "sp_rowe_bmw_gt3",
        "name": "ROWE Racing BMW GT3 Seat",
        "archetype": "works",
        "archetype_label": "WORKS SEAT",
        "tier": 4,
        "duration": 6,
        "req": {"min_rating": 4.6, "min_license": "Nordschleife DPN", "any_of": {"ta_golds": 4, "wins": 2, "podiums": 4}},
        "perks": {"repair_disc": 0.60, "ta_ring_bonus": 0.15, "license_disc": 1.00, "free_tf": True, "race_dmg_disc": 0.80, "podium_bonus": 1800, "win_bonus": 3000, "retainer": 900, "driver_split": 0.60},
        "loaner_cars": ["bmw_m4_gt3_evo", "audi_r8_lms_gt3_evo2", "ford_mustang_gt3"],
        "clause": {"type": "race_podium", "target": 2, "label": "Score 2+ Podiums (100% Int. A fee waived · 60% split on loaner)"},
        "completion_bonus": 5500,
        "pitch": "Nürburgring 24h winners offering a BMW M4 GT3 EVO race seat + full FIA International A fee coverage!",
    },
    # 4. Factory Works Deals (Top tier — Full GT3/F1 seats, 100% License & Damage Covered, High Retainer!)
    {
        "id": "sp_factory_gt3",
        "name": "Factory GT3 Works Programme",
        "archetype": "factory",
        "archetype_label": "FACTORY WORKS",
        "tier": 5,
        "duration": 8,
        "req": {"min_rating": 4.7, "min_license": "International A", "any_of": {"wins": 4, "podiums": 7, "ta_golds": 6}},
        "perks": {"repair_disc": 0.90, "ta_ring_bonus": 0.25, "license_disc": 1.00, "free_tf": True, "race_dmg_disc": 1.00, "podium_bonus": 2600, "win_bonus": 4500, "retainer": 2200, "driver_split": 0.70},
        "loaner_cars": ["bmw_m4_gt3_evo", "porsche_992_gt3_r_renn", "ferrari_296_gt3", "audi_r8_lms_gt3_evo2", "ford_mustang_gt3"],
        "clause": {"type": "race_podium", "target": 4, "label": "4+ Podiums & <5% dmg (100% FIA fees & damage covered · 70% split)"},
        "completion_bonus": 10000,
        "pitch": "Full Factory GT3 contract: full GT3 fleet, 100% damage & FIA Super License covered + 2,200 € race retainer!",
    },
    {
        "id": "sp_scuderia_f1",
        "name": "Scuderia Eifel F1 Works",
        "archetype": "factory",
        "archetype_label": "FACTORY F1",
        "tier": 5,
        "duration": 8,
        "req": {"min_rating": 4.7, "min_license": "International A", "any_of": {"wins": 6, "ta_platinums": 2}},
        "perks": {"repair_disc": 1.00, "ta_ring_bonus": 0.30, "license_disc": 1.00, "free_tf": True, "race_dmg_disc": 1.00, "podium_bonus": 3800, "win_bonus": 6500, "retainer": 4000, "driver_split": 0.70},
        "loaner_cars": ["ferrari_f2004", "ferrari_sf25", "ferrari_296_gt3", "ferrari_purosangue"],
        "clause": {"type": "race_podium", "target": 4, "label": "4+ Podiums (Waives 35,000 € FIA Super License + Free Ferrari F2004!)"},
        "completion_bonus": 18000,
        "pitch": "Pinnacle Formula 1 Works seat: waives your 35,000 € FIA Super License fee, loans the Ferrari F2004 & pays 4,000 €/race!",
    },
]

SPONSOR_BY_ID = {sp["id"]: sp for sp in SPONSOR_CATALOG}

DEFAULT_GARAGES = [
    {"id": "g_tf_garage", "name": "Touristenfahrten Garage", "town": "Meuspath", "slots": 3, "price": 24000, "starter": True, "trackside": True, "x": 3963.4, "z": 4856.0, "radius": 65.0},
    {"id": "g_adenau_garage", "name": "Adenau Garage", "town": "Adenau", "slots": 2, "price": 26000, "starter": True, "trackside": False, "x": 1838.9, "z": 920.2, "radius": 65.0},
    {"id": "g_motor_milk", "name": "Motor Milk Speedhouse & Garage", "town": "Quiddelbach", "slots": 4, "price": 38000, "starter": False, "trackside": False, "x": 1721.4, "z": 4550.0, "radius": 65.0},
    {"id": "g_teststrecke_garage", "name": "Teststrecke Garage", "town": "Nurburg", "slots": 3, "price": 45000, "starter": True, "trackside": True, "x": 1422.0, "z": 6824.5, "radius": 70.0},
    {"id": "g_hist_fahrerlager", "name": "Historisches Fahrerlager Nurburgring", "town": "Nurburg", "slots": 5, "price": 75000, "starter": False, "trackside": True, "x": 2911.3, "z": 5923.1, "radius": 75.0},
    {"id": "g_bmw_m_testcenter", "name": "BMW M Testcenter Garage", "town": "Nurburg", "slots": 7, "price": 105000, "starter": False, "trackside": True, "x": 2907.4, "z": 5526.1, "radius": 65.0},
    {"id": "g_gp_fahrerlager", "name": "Nurburgring GP Fahrerlager", "town": "Nurburg", "slots": 10, "price": 140000, "starter": False, "trackside": True, "x": 2533.2, "z": 6160.2, "radius": 100.0}
]

DEFAULT_ZONES = [
    {"id": "z_mp_tf", "name": "Touristenfahrten", "type": "Meeting Point", "town": "Meuspath", "x": 4041.4, "z": 4816.3, "radius": 70.0},
    {"id": "z_mp_quiddelbach", "name": "Quiddelbach", "type": "Meeting Point", "town": "Quiddelbach", "x": 1911.9, "z": 4432.1, "radius": 70.0},
    {"id": "z_mp_herschbroich", "name": "Herschbroich", "type": "Meeting Point", "town": "Herschbroich", "x": 4157.4, "z": 2647.6, "radius": 70.0},
    {"id": "z_mp_drees", "name": "Drees", "type": "Meeting Point", "town": "Drees", "x": 6115.7, "z": 5546.8, "radius": 70.0},
    {"id": "z_mp_welcherath", "name": "Welcherath", "type": "Meeting Point", "town": "Welcherath", "x": 3587.6, "z": 7630.1, "radius": 70.0},
    {"id": "z_mp_wimbach", "name": "Wimbach", "type": "Meeting Point", "town": "Wimbach", "x": 100.5, "z": 2866.5, "radius": 70.0},
    {"id": "z_mp_mullenbach", "name": "Mullenbach", "type": "Meeting Point", "town": "Mullenbach", "x": 551.1, "z": 7679.5, "radius": 70.0},
    {"id": "z_mp_kottenborn", "name": "Kottenborn", "type": "Meeting Point", "town": "Kottenborn", "x": -505.7, "z": 4121.9, "radius": 70.0},
    {"id": "z_mp_adenau", "name": "Adenau", "type": "Meeting Point", "town": "Adenau", "x": 1507.1, "z": 842.0, "radius": 70.0},
    {"id": "z_mp_honerath", "name": "Honerath", "type": "Meeting Point", "town": "Honerath", "x": -716.1, "z": 1371.5, "radius": 70.0},
    {"id": "z_mp_bundesstrasse", "name": "Bundesstrasse", "type": "Meeting Point", "town": "Adenau", "x": 8166.5, "z": 605.6, "radius": 80.0},
    {"id": "z_mp_barweiler", "name": "Barweiler", "type": "Meeting Point", "town": "Barweiler", "x": -3288.3, "z": 3696.0, "radius": 70.0},
    {"id": "z_mp_wirft", "name": "Wirft", "type": "Meeting Point", "town": "Wirft", "x": -4048.9, "z": 2008.4, "radius": 80.0},
    {"id": "z_hotel_ring", "name": "Hotel am Ring", "type": "Hotel", "town": "Meuspath", "x": 4348.8, "z": 4769.7, "radius": 70.0},
    {"id": "z_hotel_motorsport", "name": "Nurburgring Motorsport Hotel", "type": "Hotel", "town": "Nurburg", "x": 2538.3, "z": 6555.3, "radius": 80.0},
    {"id": "z_hotel_congress", "name": "Nurburgring Congress Hotel", "type": "Hotel", "town": "Nurburg", "x": 2380.3, "z": 6506.1, "radius": 80.0},
    {"id": "z_hotel_ferienpark", "name": "Nurburgring Ferienpark", "type": "Hotel", "town": "Drees", "x": 6431.2, "z": 5422.7, "radius": 70.0},
    {"id": "z_hotel_ring_inn", "name": "The Ring Inn", "type": "Hotel", "town": "Adenau", "x": 3072.8, "z": 2069.9, "radius": 65.0},
    {"id": "z_hotel_nordschleife", "name": "Hotel an der Nordschleife", "type": "Hotel", "town": "Adenau", "x": 2968.9, "z": 1472.5, "radius": 65.0},
    {"id": "z_rest_zurnurburg", "name": "Zur Nurburg", "type": "Restaurant", "town": "Nurburg", "x": 3054.4, "z": 4935.0, "radius": 60.0},
    {"id": "z_rest_pistenklause", "name": "Restaurant Pistenklause", "type": "Restaurant", "town": "Nurburg", "x": 3065.9, "z": 5345.3, "radius": 60.0},
    {"id": "z_rest_mammamia", "name": "Mamma Mia Paddock", "type": "Restaurant", "town": "Nurburg", "x": 2929.7, "z": 5565.5, "radius": 60.0},
    {"id": "z_rest_simlounge", "name": "Nurburgring Sim Racing Lounge & Bar", "type": "Restaurant", "town": "Nurburg", "x": 2582.7, "z": 6409.2, "radius": 160.0},
    {"id": "z_rest_cockpit", "name": "Bistro Cockpit", "type": "Restaurant", "town": "Adenau", "x": 2913.8, "z": 1476.1, "radius": 60.0},
    {"id": "z_rest_ventisette", "name": "27 Ventisette", "type": "Restaurant", "town": "Adenau", "x": 2799.6, "z": 1428.3, "radius": 60.0},
    {"id": "z_rest_pitstop247", "name": "PitStop 24/7 Automatenkiosk", "type": "Restaurant", "town": "Adenau", "x": 1537.8, "z": 861.2, "radius": 60.0},
    {"id": "z_rest_finemore", "name": "Fine & More Restaurant by Florian", "type": "Restaurant", "town": "Adenau", "x": 1137.7, "z": 692.0, "radius": 60.0},
    {"id": "z_rest_mediterraneo", "name": "Mediterraneo Pizzeria & Restaurant", "type": "Restaurant", "town": "Adenau", "x": 945.4, "z": 482.1, "radius": 60.0},
    {"id": "z_gas_bundesstrasse", "name": "Bundesstrasse Tankstelle", "type": "Gas Station", "town": "Meuspath", "x": 5075.2, "z": 4290.3, "radius": 80.0},
    {"id": "z_gas_nordschleife", "name": "Nurburgring Nordschleife Tankstelle", "type": "Gas Station", "town": "Nurburg", "x": 2815.9, "z": 5709.7, "radius": 120.0},
    {"id": "z_gas_adenau", "name": "Adenau Tankstelle", "type": "Gas Station", "town": "Adenau", "x": 2790.2, "z": 1332.2, "radius": 65.0},
    {"id": "z_gas_barweiler_ost", "name": "Barweiler Tankstelle Ost", "type": "Gas Station", "town": "Barweiler", "x": -3657.4, "z": 3617.2, "radius": 80.0},
    {"id": "z_gas_barweiler_west", "name": "Barweiler Tankstelle Westen", "type": "Gas Station", "town": "Barweiler", "x": -3751.0, "z": 3605.2, "radius": 80.0},
    {"id": "z_rest_fangio", "name": "Statue von Juan Manuel Fangio", "type": "POI", "town": "Nurburg", "x": 2640.7, "z": 6260.6, "radius": 60.0},
    {"id": "z_rest_adenejong", "name": "Skulptur Addene Jong", "type": "POI", "town": "Adenau", "x": 1396.7, "z": 823.5, "radius": 60.0},
    {"id": "z_rest_silberpfeil", "name": "Silberpfeil", "type": "POI", "town": "Adenau", "x": 1050.4, "z": 620.0, "radius": 60.0},
    {"id": "z_poi_ticket_tf", "name": "Ticketverkauf Touristenfahrten", "type": "POI", "town": "Meuspath", "x": 3979.9, "z": 4760.5, "radius": 60.0},
    {"id": "z_poi_ringspeed", "name": "Ring Speed Motorsport", "type": "POI", "town": "Meuspath", "x": 4446.4, "z": 4925.1, "radius": 60.0},
    {"id": "z_poi_rsr", "name": "RSR Nurburg", "type": "POI", "town": "Nurburg", "x": 3429.8, "z": 4988.1, "radius": 60.0},
    {"id": "z_poi_jlr", "name": "Jaguar Land Rover Test Centre", "type": "POI", "town": "Meuspath", "x": 4663.1, "z": 4580.9, "radius": 65.0},
    {"id": "z_poi_burgruine", "name": "Burgruine Nurburg", "type": "POI", "town": "Nurburg", "x": 3099.5, "z": 4813.4, "radius": 175.0},
    {"id": "z_poi_hyundain", "name": "Hyundai N Lounge", "type": "POI", "town": "Meuspath", "x": 5039.0, "z": 4437.0, "radius": 60.0},
    {"id": "z_poi_nurblife", "name": "NurbLife", "type": "POI", "town": "Nurburg", "x": 3039.9, "z": 5275.2, "radius": 60.0},
    {"id": "z_poi_rent4ring", "name": "Rent4Ring", "type": "POI", "town": "Nurburg", "x": 2989.9, "z": 5226.6, "radius": 60.0},
    {"id": "z_poi_tyretrade", "name": "Tyre Trade Centre", "type": "POI", "town": "Meuspath", "x": 5134.2, "z": 4505.4, "radius": 60.0},
    {"id": "z_poi_vulcan", "name": "Vulcan Alpha", "type": "POI", "town": "Meuspath", "x": 5179.0, "z": 4378.3, "radius": 60.0},
    {"id": "z_poi_blackfalcon", "name": "Black Falcon GmbH & Co. KG", "type": "POI", "town": "Meuspath", "x": 5200.3, "z": 4423.4, "radius": 60.0},
    {"id": "z_poi_schwalben", "name": "Schwalbenschwanz-Kurve", "type": "POI", "town": "Meuspath", "x": 5233.2, "z": 3488.2, "radius": 150.0},
    {"id": "z_poi_kartbahn", "name": "RING'KARTBAHN", "type": "POI", "town": "Nurburg", "x": 2647.4, "z": 6218.8, "radius": 65.0},
    {"id": "z_poi_brunnchen", "name": "Brunnchen-Kurve", "type": "POI", "town": "Wimbach", "x": 6879.7, "z": 2198.6, "radius": 185.0},
    {"id": "z_poi_parken_adenau", "name": "Parken bei Adenau", "type": "POI", "town": "Adenau", "x": 3045.8, "z": 1084.3, "radius": 80.0},
    {"id": "z_poi_kaiser_turm", "name": "Kaiser Wilhelm Turm", "type": "POI", "town": "Adenau", "x": 7196.9, "z": 432.3, "radius": 150.0},
    {"id": "z_poi_honerath_view", "name": "Honerath Aussichtspunkt", "type": "POI", "town": "Honerath", "x": -1564.5, "z": 1024.2, "radius": 80.0}
]

TIME_TRIAL_ROUTES = [
    {"id": "tt_meuspath_nurburg", "name": "Meuspath-Nurburg Bergauf", "start_name": "Meuspath (L93)", "sx": 4563.8, "sz": 5434.9, "end_name": "Nurburgring Motorsport Hotel", "ex": 2714.3, "ez": 6758.0, "gold_sec": 120, "silver_sec": 149, "bronze_sec": 190, "prize": 820, "xp": 130},
    {"id": "tt_verborgene", "name": "Verborgene Strecke", "start_name": "Meuspath (B258)", "sx": 4900.1, "sz": 4206.7, "end_name": "Herschbroich", "ex": 4575.4, "ez": 2859.2, "gold_sec": 77, "silver_sec": 97, "bronze_sec": 125, "prize": 650, "xp": 110},
    {"id": "tt_meuspath_welcherath", "name": "Meuspath-Welcherath Bergauf", "start_name": "Meuspath (Dottingen)", "sx": 5545.6, "sz": 4426.8, "end_name": "Welcherath", "ex": 4228.7, "ez": 7675.8, "gold_sec": 143, "silver_sec": 177, "bronze_sec": 225, "prize": 960, "xp": 150},
    {"id": "tt_adenau_meuspath", "name": "Adenau-Meuspath Bergauf", "start_name": "Breidscheid (Ring Inn)", "sx": 3104.4, "sz": 2259.2, "end_name": "Bundesstrasse Tankstelle", "ex": 4929.4, "ez": 4194.3, "gold_sec": 97, "silver_sec": 121, "bronze_sec": 155, "prize": 740, "xp": 120},
    {"id": "tt_kottenborn_quiddelbach", "name": "Kottenborn-Quiddelbach Bergab", "start_name": "Kottenborn", "sx": -397.6, "sz": 4292.1, "end_name": "Quiddelbach (Motor Milk)", "ex": 1802.1, "ez": 4803.2, "gold_sec": 111, "silver_sec": 138, "bronze_sec": 176, "prize": 800, "xp": 130},
    {"id": "tt_mullenbach_quiddelbach", "name": "Mullenbach-Quiddelbach Bergauf", "start_name": "Mullenbach", "sx": 622.7, "sz": 7762.5, "end_name": "Quiddelbach (Motor Milk)", "ex": 1842.4, "ez": 4635.9, "gold_sec": 127, "silver_sec": 158, "bronze_sec": 202, "prize": 890, "xp": 140},
    {"id": "tt_wimbach_adenau", "name": "Wimbach-Adenau Bergab", "start_name": "Wimbach", "sx": -191.8, "sz": 3244.5, "end_name": "Adenau", "ex": 623.9, "ez": 1363.0, "gold_sec": 84, "silver_sec": 105, "bronze_sec": 134, "prize": 660, "xp": 110},
    {"id": "tt_adenau_bergab", "name": "Adenau Bergab", "start_name": "Bundesstrasse (East)", "sx": 8040.0, "sz": 441.3, "end_name": "Parken bei Adenau", "ex": 3672.8, "ez": 855.1, "gold_sec": 161, "silver_sec": 199, "bronze_sec": 253, "prize": 1050, "xp": 165},
    {"id": "tt_honerath_wirft", "name": "Honerath-Wirft Bergab", "start_name": "Honerath", "sx": -878.4, "sz": 1327.2, "end_name": "Wirft", "ex": -3561.8, "ez": 1874.6, "gold_sec": 109, "silver_sec": 135, "bronze_sec": 173, "prize": 780, "xp": 125},
    {"id": "tt_barweiler_wimbach", "name": "Barweiler-Wimbach Bergab", "start_name": "Barweiler", "sx": -2646.6, "sz": 3801.8, "end_name": "Wimbach", "ex": -370.8, "ez": 3126.5, "gold_sec": 93, "silver_sec": 116, "bronze_sec": 148, "prize": 720, "xp": 120},
    {"id": "tt_barweilermuhle", "name": "Barweilermuhle Bergab", "start_name": "Barweiler (South)", "sx": -2991.2, "sz": 3323.2, "end_name": "Barweilermuhle", "ex": -2739.4, "ez": 1613.7, "gold_sec": 85, "silver_sec": 106, "bronze_sec": 136, "prize": 680, "xp": 115}
]

EIFEL_SPRINT_ROUTES = [
    {"id": "sr_meuspath_adenau",     "name": "Meuspath–Adenau Rennen",        "start_name": "Meuspath (L93)",         "sx": 3878.0,  "sz": 5004.4, "end_name": "Breidscheid / Adenau", "ex": 3168.0,  "ez": 2353.9},
    {"id": "sr_adenau",              "name": "Adenau Rennen",                 "start_name": "Adenau East",            "sx": 2724.5,  "sz": 1202.0, "end_name": "Bundesstrasse East",   "ex": 7892.3,  "ez": 293.2},
    {"id": "sr_welcherath_meuspath", "name": "Welcherath–Meuspath Rennen",    "start_name": "Welcherath",             "sx": 4140.8,  "sz": 7704.5, "end_name": "Meuspath (Dottingen)", "ex": 5584.8,  "ez": 4181.4},
    {"id": "sr_nurburg",             "name": "Nürburg Rennen",                "start_name": "Nurburgring GP Hotels",  "sx": 2522.3,  "sz": 6713.4, "end_name": "Mullenbach / GP West", "ex": 1714.3,  "ez": 6521.6},
    {"id": "sr_wirft_adenau",        "name": "Wirft–Adenau Rennen",           "start_name": "Wirft",                  "sx": -3659.8, "sz": 1922.3, "end_name": "Adenau West",          "ex": 938.9,   "ez": 533.9},
    {"id": "sr_nurburg_barweiler",   "name": "Nürburg–Barweilermühle Rennen", "start_name": "Nurburg West",           "sx": 1741.1,  "sz": 6491.7, "end_name": "Barweilermuhle",       "ex": -5067.1, "ez": 2349.0},
]

CARGO_RANK = {"none": 0, "small": 1, "medium": 2, "large": 3}
RANK_TO_CARGO = {0: "none", 1: "small", 2: "medium", 3: "large"}

# Real Eifel road speed camera ("Blitzer") pool — 2 random cameras are placed each session!
SPEED_CAMERA_SPOTS = [
    {"id": "cam_tf_b258",      "name": "Meuspath / TF Approach (B258)",    "x": 4018.5, "z": 4781.2, "limit": 50},
    {"id": "cam_nurburg_b258", "name": "Nurburg Tankstelle (B258)",        "x": 2917.5, "z": 5697.7, "limit": 50},
    {"id": "cam_nurburg_east", "name": "Nurburg East Gate (L93)",          "x": 3473.9, "z": 4856.7, "limit": 50},
    {"id": "cam_breidscheid",  "name": "Breidscheid / Ring Inn (B257)",    "x": 3107.5, "z": 2111.2, "limit": 50},
    {"id": "cam_adenau_west",  "name": "Adenau West Entry (B257)",         "x": 837.4,  "z": 461.3,  "limit": 50},
    {"id": "cam_adenau_town",  "name": "Adenau Zentrum (B257)",            "x": 1507.1, "z": 842.0,  "limit": 50},
    {"id": "cam_quiddelbach",  "name": "Quiddelbach Village (B257)",       "x": 1818.2, "z": 4632.2, "limit": 50},
    {"id": "cam_quid_70",      "name": "Quiddelbach-Nurburg Climb (B257)", "x": 1721.5, "z": 5283.8, "limit": 70},
    {"id": "cam_breid_70",     "name": "Quiddelbach-Breidscheid (B257)",   "x": 2037.6, "z": 3793.0, "limit": 70},
    {"id": "cam_mullenbach",   "name": "Mullenbach Entry (L93)",           "x": 791.9,  "z": 6333.5, "limit": 50},
    {"id": "cam_meuspath_70",  "name": "Meuspath Gewerbepark (B258)",      "x": 4900.1, "z": 4206.7, "limit": 70},
    {"id": "cam_drees",        "name": "Drees Village (B258)",             "x": 6115.7, "z": 5546.8, "limit": 50},
]

# Contextual First-Time Tutorial Tip Cards (shown once per system, toggleable in Settings)
TUTORIAL_TIPS = {
    "welcome_eifel": {
        "title": "WELCOME TO EVO-RP",
        "body": "Press TAB to open or hide the Smartphone, and Shift+TAB for the Driving HUD. Both can be rebound to any key, wheel, or gamepad button in Settings. Look for the EVO-RP icon in your Windows system tray anytime to confirm it is running.",
    },
    "dispatch_first": {
        "title": "SHIFTS & SPECIAL CONTRACTS",
        "body": "Start a Taxi, Cargo Delivery, or Ring Taxi shift for back-to-back fares with up to +25% streak bonus, or take featured Special Contracts below. Park at pickup for 5 seconds to load, then drive off to start the timer.",
    },
    "speed_camera_first": {
        "title": "SPEED CAMERA ANTI-RADAR",
        "body": "2 mobile speed cameras spawn each session. Within 100 m ahead, the 5-LED radar lights up every 20 m (green if legal, red if speeding) with a direction arrow above. Pass under the limit for a green clear signal or pay an automatic fine.",
    },
    "discovery_first": {
        "title": "EIFEL LANDMARK DISCOVERY",
        "body": "Driving past new Eifel landmarks, fuel stations, hotels, restaurants, and garages silently awards XP. Complete entire categories for cash & XP bonuses — track your progress in Eifel GPS.",
    },
    "time_attack_first": {
        "title": "EIFEL TIME ATTACKS",
        "body": "Time Attacks wait for lights out and auto-score your finish against the live online World Record for your car. Check Time Attack > Eifel Stages for unset and new-car bonus targets.",
    },
    "sponsor_first": {
        "title": "SPONSORS & WORKS SEATS",
        "body": "Maintain a 4.5★+ rating and score clean Time Attacks or Top-Half+ race finishes to attract sponsors: Parts deals cut repair bills, Club deals discount Licenses, and Works Teams loan free race cars for Daily Racing.",
    },
    "license_first": {
        "title": "RACING LICENSE READY",
        "body": "You met the on-track merit for a new DMSB / FIA Racing License! Open Club & Finance > Licenses to register. Nordschleife DPN unlocks Ring Taxi, Ring Coach, and Nordschleife events.",
    },
}

# Career Achievements & Milestones (auto-awarded with cash + XP bonuses)
ACHIEVEMENTS_CATALOG = [
    {"id": "ach_first_job",     "cat": "Dispatch",   "name": "First Fare",         "desc": "Complete your first Dispatch contract.",            "reward": 250,  "xp": 50},
    {"id": "ach_jobs_10",       "cat": "Dispatch",   "name": "Eifel Regular",      "desc": "Complete 10 Dispatch contracts.",                   "reward": 750,  "xp": 120},
    {"id": "ach_jobs_25",       "cat": "Dispatch",   "name": "King of the Ring Road","desc": "Complete 25 Dispatch contracts.",                 "reward": 1800, "xp": 250},
    {"id": "ach_five_star_5",   "cat": "Dispatch",   "name": "Five-Star Chauffeur","desc": "Earn 5 separate 5-star contract ratings.",          "reward": 900,  "xp": 150},
    {"id": "ach_km_50",         "cat": "Driving",    "name": "Sunday Cruiser",     "desc": "Drive 50 km across the Eifel.",                     "reward": 300,  "xp": 60},
    {"id": "ach_km_250",        "cat": "Driving",    "name": "Eifel Commuter",     "desc": "Drive 250 km across the Eifel.",                    "reward": 1000, "xp": 160},
    {"id": "ach_km_1000",       "cat": "Driving",    "name": "Autobahn Veteran",   "desc": "Drive 1,000 km in Career Mode.",                    "reward": 3500, "xp": 400},
    {"id": "ach_poi_10",        "cat": "Discovery",  "name": "Eifel Explorer",     "desc": "Discover 10 official Eifel landmarks.",             "reward": 500,  "xp": 100},
    {"id": "ach_poi_35",        "cat": "Discovery",  "name": "Local Guide",        "desc": "Discover 35 official Eifel landmarks.",             "reward": 1500, "xp": 220},
    {"id": "ach_poi_all",       "cat": "Discovery",  "name": "Master of Eifel",    "desc": "Discover all official Eifel landmarks & garages.",  "reward": 5000, "xp": 600},
    {"id": "ach_ta_first",      "cat": "Time Attack","name": "Against the Clock",  "desc": "Earn your first Time Attack medal.",                "reward": 400,  "xp": 80},
    {"id": "ach_ta_gold",       "cat": "Time Attack","name": "Gold Standard",      "desc": "Score a Gold or Platinum Time Attack vs Online WR.","reward": 1200, "xp": 180},
    {"id": "ach_ta_plat",       "cat": "Time Attack","name": "Eifel Alien",        "desc": "Score a Platinum Time Attack (<=103.0% WR).",       "reward": 3000, "xp": 350},
    {"id": "ach_btg_first",     "cat": "Ring",       "name": "Green Hell Baptism", "desc": "Complete a timed Nordschleife BTG lap.",            "reward": 500,  "xp": 100},
    {"id": "ach_btg_sub8",      "cat": "Ring",       "name": "Sub-8 Club",         "desc": "Clock a Nordschleife BTG lap under 8:00.",          "reward": 2500, "xp": 300},
    {"id": "ach_race_first",    "cat": "Racing",     "name": "Lights Out",         "desc": "Finish your first official Circuit or Sprint Race.","reward": 500,  "xp": 90},
    {"id": "ach_podium_first",  "cat": "Racing",     "name": "Champagne Shower",   "desc": "Finish on the Podium in an official race.",         "reward": 1200, "xp": 180},
    {"id": "ach_win_first",     "cat": "Racing",     "name": "Checkered Flag",     "desc": "Win an official race (P1).",                        "reward": 2200, "xp": 280},
    {"id": "ach_works_seat",    "cat": "Sponsors",   "name": "Factory Call-Up",    "desc": "Sign a Works Seat or Factory sponsor contract.",    "reward": 1500, "xp": 200},
    {"id": "ach_car_first",     "cat": "Fleet",      "name": "Keys in Hand",       "desc": "Buy your first personal vehicle.",                  "reward": 400,  "xp": 75},
    {"id": "ach_supercar",      "cat": "Fleet",      "name": "Dream Machine",      "desc": "Own a vehicle worth 200,000 EUR or more.",          "reward": 2500, "xp": 300},
    {"id": "ach_garages_3",     "cat": "Fleet",      "name": "Eifel Real Estate",  "desc": "Own 3 or more official Eifel garages.",             "reward": 2000, "xp": 250},
]

DEFAULT_SPONSOR_CATALOG = _copy.deepcopy(SPONSOR_CATALOG)
DEFAULT_LICENSE_CATALOG = _copy.deepcopy(LICENSE_CATALOG)
DEFAULT_ACHIEVEMENTS_CATALOG = _copy.deepcopy(ACHIEVEMENTS_CATALOG)
DEFAULT_JOB_RATES = {
    "taxi":          [45.0,  28.0],
    "vip_taxi":      [90.0,  52.0],
    "freight_1":     [40.0,  26.0],
    "freight_2":     [65.0,  38.0],
    "freight_3":     [110.0, 58.0],
    "car_delivery":  [75.0,  36.0],
    "tf_taxi":       [140.0, 48.0],
    "tf_client_car": [160.0, 52.0],
}
JOB_RATES_LIVE = {k: tuple(v) for k, v in DEFAULT_JOB_RATES.items()}


def reload_catalog_overrides():
    """Reloads cars, sponsors, licenses, achievements, and job rates in-place from Admin JSON overrides."""
    import json as _j, os as _o
    from paths import bundle_path as _bp
    # 1. Cars override
    fresh_cars = _copy.deepcopy(DEFAULT_CAR_CATALOG)
    try:
        p = _bp("eifel_cars_override.json")
        if _o.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                ovr = _j.load(f)
            if isinstance(ovr, dict):
                for c in fresh_cars:
                    if c["id"] in ovr and isinstance(ovr[c["id"]], dict):
                        c.update(ovr[c["id"]])
    except Exception:
        pass
    CAR_CATALOG[:] = fresh_cars
    CAR_BY_ID.clear()
    CAR_BY_ID.update({c["id"]: c for c in CAR_CATALOG})

    # 2. Sponsors override
    fresh_sp = _copy.deepcopy(DEFAULT_SPONSOR_CATALOG)
    try:
        p = _bp("eifel_sponsors.json")
        if _o.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                sp_in = _j.load(f)
            if isinstance(sp_in, list) and len(sp_in) > 0:
                fresh_sp = sp_in
    except Exception:
        pass
    SPONSOR_CATALOG[:] = fresh_sp
    SPONSOR_BY_ID.clear()
    SPONSOR_BY_ID.update({sp["id"]: sp for sp in SPONSOR_CATALOG if isinstance(sp, dict) and sp.get("id")})

    # 3. Progression override (licenses, achievements, job_rates)
    fresh_lic = _copy.deepcopy(DEFAULT_LICENSE_CATALOG)
    fresh_ach = _copy.deepcopy(DEFAULT_ACHIEVEMENTS_CATALOG)
    fresh_jr = {k: tuple(v) for k, v in DEFAULT_JOB_RATES.items()}
    try:
        p = _bp("eifel_progression.json")
        if _o.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                prog = _j.load(f)
            if isinstance(prog, dict):
                if isinstance(prog.get("licenses"), list) and prog["licenses"]:
                    fresh_lic = prog["licenses"]
                if isinstance(prog.get("achievements"), list) and prog["achievements"]:
                    fresh_ach = prog["achievements"]
                if isinstance(prog.get("job_rates"), dict):
                    for k, v in prog["job_rates"].items():
                        if k in fresh_jr and isinstance(v, (list, tuple)) and len(v) == 2:
                            fresh_jr[k] = (float(v[0]), float(v[1]))
    except Exception:
        pass
    LICENSE_CATALOG[:] = fresh_lic
    ACHIEVEMENTS_CATALOG[:] = fresh_ach
    JOB_RATES_LIVE.clear()
    JOB_RATES_LIVE.update(fresh_jr)


reload_catalog_overrides()
