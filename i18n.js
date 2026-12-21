// EVO-RP Internationalization (EN, DE, FR, ES, IT) & Units (KM / MI)
// Strict rule: translate every common UI word & insurance type, NEVER translate locations, car names/variants, sponsors, or people names.

window.UI_UNIT = 'km';
window.UI_LANG = 'en';

const KM_TO_MI = 0.621371;
const M_TO_FT = 3.28084;

const SPEED_LIMIT_MPH_MAP = {
  20: 15, 30: 20, 40: 25, 50: 30, 60: 35, 70: 45, 80: 50, 90: 55, 100: 60, 110: 70, 120: 75, 130: 80
};

function fmtLimit(kmh) {
  const n = Math.round(Number(kmh) || 0);
  if (n <= 0) return n;
  if (window.UI_UNIT !== 'mi') return n;
  if (SPEED_LIMIT_MPH_MAP[n] !== undefined) return SPEED_LIMIT_MPH_MAP[n];
  return Math.max(5, Math.round((n * KM_TO_MI) / 5) * 5);
}

function fmtSpeed(kmh) {
  const n = Number(kmh) || 0;
  if (window.UI_UNIT === 'mi') return `${Math.round(n * KM_TO_MI)} mph`;
  return `${Math.round(n)} km/h`;
}

function fmtDist(km, decimals = 1) {
  const n = Number(km) || 0;
  if (window.UI_UNIT === 'mi') return `${(n * KM_TO_MI).toFixed(decimals)} mi`;
  return `${n.toFixed(decimals)} km`;
}

function fmtDistInt(km) {
  const n = Number(km) || 0;
  if (window.UI_UNIT === 'mi') return `${Math.round(n * KM_TO_MI).toLocaleString()} mi`;
  return `${Math.round(n).toLocaleString()} km`;
}

function convertUnitsText(str) {
  if (!str || window.UI_UNIT !== 'mi') return String(str == null ? '' : str);
  let s = String(str);
  // Speeds: "78 km/h" or "< 5 KM/H"
  s = s.replace(/(\d+(?:[.,]\d+)?)\s*(km\/h|KM\/H)/g, (_, num, u) => {
    const v = parseFloat(num.replace(',', '.'));
    if (!Number.isFinite(v)) return _;
    const mph = SPEED_LIMIT_MPH_MAP[Math.round(v)] !== undefined && !num.includes('.') ? SPEED_LIMIT_MPH_MAP[Math.round(v)] : Math.round(v * KM_TO_MI);
    return `${mph} ${u === 'KM/H' ? 'MPH' : 'mph'}`;
  });
  // Kilometers: "12.4 km", "300 KM", "1,250 km"
  s = s.replace(/(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(km|KM)\b/g, (_, num, u) => {
    const v = parseFloat(num.replace(/,/g, ''));
    if (!Number.isFinite(v)) return _;
    const mi = v * KM_TO_MI;
    const out = num.includes('.') ? mi.toFixed(1) : (v >= 100 ? Math.round(mi).toLocaleString() : mi.toFixed(1));
    return `${out} ${u === 'KM' ? 'MI' : 'mi'}`;
  });
  // Meters: "450 m" (only standalone space + m, never "15m" or "min")
  s = s.replace(/(\d+(?:\.\d+)?)\s+m\b/g, (_, num) => {
    const v = parseFloat(num);
    if (!Number.isFinite(v)) return _;
    const ft = Math.round(v * M_TO_FT);
    if (ft >= 1000) return `${(v / 1000 * KM_TO_MI).toFixed(2)} mi`;
    return `${ft} ft`;
  });
  return s;
}

const I18N = {
  de: {
    // Top bar & Dreaming
    "DREAMING": "TRÄUMEN", "AWAKE": "WACH", "SWITCH": "WECHSELN", "HUD": "HUD", "HUD Off": "HUD Aus",
    "WAKE UP": "AUFWACHEN", "SELECT SAVE SLOT": "SPIELSTAND WÄHLEN", "Back": "Zurück",
    "Return to Dreaming": "Zurück ins Träumen", "Pause HUD, economy & penalties": "HUD, Wirtschaft & Strafen pausieren",
    "Change Save Slot": "Spielstand wechseln", "Switch, rename, copy or manage 3 slots": "3 Spielstände verwalten, umbenennen oder kopieren",
    "Use \"It Was All a Dream\" Token": "„Alles nur ein Traum“-Token nutzen",
    "Load": "Laden", "Rename": "Umbenennen", "Copy": "Kopieren", "Reset": "Zurücksetzen", "Delete": "Löschen",
    "New Career": "Neue Karriere", "Cancel": "Abbrechen", "Confirm": "Bestätigen", "Close": "Schließen",
    "CLOSE EVO-RP?": "EVO-RP SCHLIESSEN?", "CAREER ACTIVE": "KARRIERE AKTIV", "CONFIRM": "BESTÄTIGEN",
    "All career HUD, economy, rentals, and penalties are paused while dreaming. Wake up to pick your save slot.": "Karriere-HUD, Wirtschaft, Mieten und Strafen sind im Traummodus pausiert. Wache auf, um deinen Spielstand zu wählen.",
    "Start a fresh Eifel career in this slot.": "Starte eine neue Eifel-Karriere in diesem Slot.",
    // Home & App Titles
    "Dispatch": "Aufträge", "Race": "Rennen", "Time Attack": "Zeitfahren", "Dealership": "Autohaus",
    "Garage": "Garage", "Club & Finance": "Club & Finanzen", "Pit Stop": "Boxenstopp", "Eifel GPS": "Eifel GPS",
    "Settings": "Einstellungen", "Career Log": "Karriere-Log", "No activity yet": "Noch keine Aktivität",
    "CAREER AUTOMATION": "KARRIERE-AUTOMATIK", "ACTIVE": "AKTIV", "RACE": "RENNEN", "LIVE": "LIVE", "DMG": "SCHADEN", "OIL": "ÖL",
    // Bottom Dock & Profile
    "NOW DRIVING": "AKTUELLES AUTO", "OWNED": "EIGENTUM", "RENTAL": "MIETWAGEN", "NO VEHICLE": "KEIN FAHRZEUG",
    "No Active Vehicle": "Kein aktives Fahrzeug", "Cargo": "Fracht", "Damage": "Schaden", "seat": "Sitz", "seats": "Sitze",
    "DRIVER & VEHICLE PROFILE": "FAHRER- & FAHRZEUGPROFIL", "▼ CLOSE": "▼ SCHLIESSEN",
    "DRIVER VITALS & PROGRESSION": "VITALE WERTE & FORTSCHRITT", "NUTRITION": "ERNÄHRUNG", "ENERGY": "ENERGIE",
    "Net Worth": "Nettovermögen", "Active Debt": "Offene Schulden", "Sponsor": "Sponsor", "License": "Lizenz",
    "ACTIVE VEHICLE": "AKTIVES FAHRZEUG", "FUEL TANK": "TANK", "Variant": "Variante", "Trim": "Ausstattung",
    "Insurance": "Versicherung", "Cargo / Seats": "Fracht / Sitze", "Car Odometer": "Kilometerstand",
    "Oil & Brakes": "Öl & Bremsen", "Resale Value": "Wiederverkauf", "Workshop Spend": "Werkstattkosten",
    "THIS SESSION · EARNED VS SPENT": "DIESE SITZUNG · EINNAHMEN VS AUSGABEN",
    "Earned": "Verdient", "Spent": "Ausgegeben", "Session Net": "Sitzungs-Netto", "Jobs Done": "Erledigte Jobs",
    "Fuel": "Treibstoff", "Repairs": "Reparaturen", "Fines": "Bußgelder", "Rentals": "Mieten", "Other": "Sonstiges",
    "CAREER STATISTICS": "KARRIERE-STATISTIKEN", "Garage Fleet": "Fuhrpark", "Owned Garages": "Eigene Garagen",
    "Total Distance": "Gesamtdistanz", "Time Driven": "Fahrzeit", "Lifetime Earned": "Gesamteinnahmen",
    "Contracts Done": "Verträge erledigt", "Cars Delivered": "Autos geliefert", "Daily Races": "Tagesrennen",
    "Time Trials": "Zeitfahren", "Clean Ring Laps": "Saubere Ring-Runden", "Eifel Landmarks": "Eifel-Wahrzeichen",
    "Blitzer Fines": "Blitzer-Strafen", "CAREER LEVELS & UNLOCKS": "KARRIERE-LEVEL & FREISCHALTUNGEN",
    "ACHIEVEMENTS & MILESTONES": "ERFOLGE & MEILENSTEINE", "UNLOCKED": "FREIGESCHALTET", "NEXT": "NÄCHSTES", "LOCKED": "GESPERRT", "DONE": "ERLEDIGT",
    // Insurance types (explicitly requested!)
    "Liability": "Haftpflicht", "Full Cover": "Vollkasko", "Expired": "Abgelaufen", "Track Exempt": "Rennstrecke",
    "Track Only": "Nur Rennstrecke", "Client Cover": "Kundenschutz", "Team Cover": "Teamschutz", "Rental Cover": "Mietschutz",
    "Renew Liability": "Haftpflicht erneuern", "Upgrade Full Cover": "Auf Vollkasko upgraden", "Renew Full Cover": "Vollkasko erneuern",
    "Buy Liability": "Haftpflicht kaufen", "Buy Full Cover": "Vollkasko kaufen", "Auto-Renew": "Auto-Verlängerung",
    // Dispatch & Jobs
    "START YOUR SHIFT": "SCHICHT STARTEN", "SPECIAL CONTRACTS": "SONDERAUFTRÄGE", "MISSION LOG": "AUFTRAGSLOG",
    "Cargo Delivery": "Frachtlieferung", "Taxi Shift": "Taxi-Schicht", "Ring Taxi": "Ring-Taxi",
    "ON DUTY": "IM DIENST", "Accept": "Annehmen", "Decline": "Ablehnen", "End Shift": "Schicht beenden", "END SHIFT": "SCHICHT BEENDEN",
    "CANCEL": "ABBRECHEN", "Wait": "Warten", "Pickup": "Abholung", "Destination": "Ziel", "Searching": "Suche...",
    "Park stationary at pickup to load.": "Zum Beladen am Abholort anhalten.",
    "CARGO": "FRACHT", "TAXI": "TAXI", "RING TAXI": "RING-TAXI", "CAR DELIVERY": "AUTOLIEFERUNG", "PIT DELIVERY": "BOXENLIEFERUNG", "RING COACH": "RING-COACH",
    "SMALL CARGO": "KLEINE FRACHT", "MEDIUM CARGO": "MITTLERE FRACHT", "LARGE CARGO": "GROSSE FRACHT",
    "FRAGILE": "ZERBRECHLICH", "URGENT": "EILIG", "STRICT": "STRENG", "DAREDEVIL": "DRAUFGÄNGER",
    "SIGHTSEEING": "PANORAMA", "HOT LAP": "SCHNELLE RUNDE", "REGULAR": "NORMAL", "RARE": "SELTEN", "VIP": "VIP",
    "COMFORT": "KOMFORT", "ADRENALINE": "ADRENALIN", "CAR": "AUTO",
    "LOADING CARGO": "FRACHT WIRD GELADEN", "UNLOADING CARGO": "FRACHT WIRD ENTLADEN",
    "BOARDING PASSENGER": "FAHRGAST STEIGT EIN", "PASSENGER EXITING": "FAHRGAST STEIGT AUS",
    "INSPECTING CAR": "FAHRZEUGPRÜFUNG", "HANDOVER CHECK": "ÜBERGABEPRÜFUNG",
    "No other jobs available right now.": "Momentan keine weiteren Aufträge verfügbar.",
    // Popups & Receipts
    "SPEED CAMERA FINE": "BLITZER-BUSSGELD", "PAYMENT RECEIPT": "ZAHLUNGSBELEG", "FUEL RECEIPT": "TANKBELEG",
    "DAMAGE EVALUATION": "SCHADENSBEWERTUNG", "PAINTSHOP PREVIEW": "LACKIEREREI-VORSCHAU", "REPAIR": "REPARATUR",
    "HOTEL": "HOTEL", "RESTAURANT": "RESTAURANT", "FUEL STATION": "TANKSTELLE",
    "Dismiss": "Schließen", "Hide": "Ausblenden", "OK": "OK", "Got It": "Verstanden", "Hide Tips": "Tipps aus",
    "Not At Fault": "Nicht schuld", "Pay Cash": "Bar zahlen", "Balance": "Kontostand",
    "Front": "Vorne", "Rear": "Hinten", "Left": "Links", "Right": "Rechts", "Center": "Mitte",
    "Base Fare:": "Grundpreis:", "Speed & Smooth Tips:": "Tempo- & Komfort-Trinkgeld:", "Penalties / Damage:": "Strafen / Schaden:",
    "Bank Loan Auto-Pay (25%):": "Kredit-Tilgung (25%):",
    // Race & Time Attack
    "Eifel Sprints": "Eifel-Sprints", "Daily Racing": "Tagesrennen", "Results": "Ergebnisse",
    "Eifel Stages": "Eifel-Etappen", "Recent Runs": "Letzte Läufe", "Top Half": "Obere Hälfte", "Podium": "Podium", "Win P1": "Sieg P1",
    // Dealership & Garage
    "All Vehicles": "Alle Fahrzeuge", "Used Deals (DE Market)": "Gebrauchtwagen", "0.10 New Cars": "0.10 Neue Autos",
    "Starters (<= 25k€)": "Einsteiger (<= 25k€)", "Large Cargo": "Große Fracht", "4+ Seats (VIP Taxi)": "4+ Sitze (VIP-Taxi)",
    "Daily Race Cars": "Tagesrenn-Autos", "Search car...": "Auto suchen...",
    "Vehicle": "Fahrzeug", "Price": "Preis", "Rent/m": "Miete/m", "BUY CASH": "BAR KAUFEN", "FINANCE (25% DOWN)": "FINANZIEREN (25%)",
    "Fleet": "Fuhrpark", "Garages": "Garagen", "Collection": "Sammlung", "Owned Car": "Eigenes Auto", "Odo": "Km", "Oil": "Öl", "Dmg": "Sch.",
    "Drive": "Fahren", "Oil Service": "Ölservice", "Sell": "Verkaufen", "Official Garage": "Offizielle Garage", "Slots": "Plätze", "State": "Status",
    "BUY SELECTED OFFICIAL GARAGE": "AUSGEWÄHLTE GARAGE KAUFEN", "Select an owned car above.": "Wähle oben ein eigenes Fahrzeug.",
    "All Cars": "Alle Autos", "Driven Only": "Nur gefahrene", "Not Driven Yet": "Noch nicht gefahren", "Owned Only": "Nur eigene",
    // Club & Finance
    "Loans": "Kredite", "Sponsors": "Sponsoren", "Licenses": "Lizenzen",
    "PER-CAR INSURANCE (300 KM TERM · ADDITIVE RENEWAL)": "KFZ-VERSICHERUNG (300 KM LAUFZEIT)",
    "TAKE CASH LOAN (25% AUTO-REPAID PER EARNING)": "KREDIT AUFNEHMEN (25% AUTO-TILGUNG)",
    "Reset Career Save": "Karriere zurücksetzen", "SCOUTED SPONSOR OFFERS": "GESCOUTETE SPONSOREN-ANGEBOTE",
    "DMSB / FIA RACING LICENSES (MERIT + REGISTRATION FEE)": "DMSB / FIA RENNLIZENZEN (LEISTUNG + GEBÜHR)",
    // Pit Stop
    "Dining": "Essen", "Sleep": "Schlafen", "Road Snacks": "Snacks", "Hot Eifel Meal": "Warmes Eifel-Essen",
    "Owned Garage Rest & Meal": "Eigene Garage: Ruhe & Essen", "FREE": "GRATIS", "Hotel Standard Room": "Hotel Standardzimmer",
    "Hotel am Ring Suite": "Hotel-Suite", "Power Nap": "Kurzschlaf", "Standard Room": "Standardzimmer", "Suite": "Suite",
    "Espresso": "Espresso", "Energy Drink": "Energydrink", "Tank Full": "Tank voll", "STAY PARKED": "GEPARKT BLEIBEN", "RECOVERING": "ERHOLUNG",
    // Eifel GPS
    "All Locations": "Alle Orte", "Meeting Points": "Treffpunkte", "Restaurants": "Restaurants", "Hotels": "Hotels",
    "Gas Stations": "Tankstellen", "Landmarks & POIs": "Wahrzeichen & POIs", "Search POI...": "Ort suchen...",
    "Location": "Ort", "Type": "Typ", "Area": "Region", "Me": "Entf.",
    // Settings
    "CAREER SAVE & DREAMING": "SPIELSTAND & TRÄUMEN", "LANGUAGE & UNITS": "SPRACHE & EINHEITEN",
    "Language": "Sprache", "Units": "Einheiten", "AC EVO TELEMETRY": "AC EVO TELEMETRIE",
    "Waiting for AC EVO...": "Warte auf AC EVO...", "AC EVO LOGS FOLDER": "AC EVO LOGS-ORDNER",
    "Save": "Speichern", "Auto": "Auto", "PHONE SIZE": "HANDYGRÖSSE", "Reset HUD": "HUD zurücksetzen",
    "Compact": "Kompakt", "Standard": "Standard", "Large": "Groß",
    "SPEED LIMIT SIGN POSITION": "TEMPOLIMIT-SCHILD POSITION", "Horiz": "Horiz", "Vert": "Vert",
    "◀ Left": "◀ Links", "▲ Up": "▲ Hoch", "▼ Down": "▼ Runter", "Right ▶": "Rechts ▶",
    "HUD SAFEZONE MARGINS": "HUD-SICHERHEITSRÄNDER", "TEXT SCALE": "TEXTGRÖSSE",
    "DISPLAY & TIPS": "ANZEIGE & TIPPS", "Show Money, Level & Rating on Driving HUD": "Geld, Level & Bewertung im Fahr-HUD zeigen",
    "Show icon in Windows Taskbar (off = Tray only)": "Symbol in Windows-Taskleiste zeigen (aus = nur Tray)",
    "Show first-time tips": "Erstmalige Tipps anzeigen", "Reset Tips": "Tipps zurücksetzen", "Reset Warnings": "Warnungen zurücksetzen",
    "Auto-close overlay when AC EVO exits": "Overlay beim Beenden von AC EVO automatisch schließen",
    "CONTROLS & LAUNCH": "STEUERUNG & START", "Bind": "Belegen", "Create": "Erstellen", "Open": "Öffnen", "Check": "Prüfen", "Update": "Aktualisieren",
    "Admin Control Panel": "Admin-Kontrollpanel", "Save & Config Folder": "Speicher- & Konfig-Ordner", "App Updates": "App-Updates",
    "Desktop Shortcut": "Desktop-Verknüpfung",
  },
  fr: {
    "DREAMING": "EN RÊVE", "AWAKE": "ÉVEILLÉ", "SWITCH": "CHANGER", "HUD": "HUD", "HUD Off": "HUD Off",
    "WAKE UP": "SE RÉVEILLER", "SELECT SAVE SLOT": "CHOISIR UN EMPLACEMENT", "Back": "Retour",
    "Return to Dreaming": "Retourner rêver", "Pause HUD, economy & penalties": "Mettre en pause le HUD, l'économie et les amendes",
    "Change Save Slot": "Changer d'emplacement", "Switch, rename, copy or manage 3 slots": "Gérer, renommer ou copier les 3 sauvegardes",
    "Use \"It Was All a Dream\" Token": "Utiliser un jeton « Tout n'était qu'un rêve »",
    "Load": "Charger", "Rename": "Renommer", "Copy": "Copier", "Reset": "Réinitialiser", "Delete": "Supprimer",
    "New Career": "Nouvelle carrière", "Cancel": "Annuler", "Confirm": "Confirmer", "Close": "Fermer",
    "CLOSE EVO-RP?": "FERMER EVO-RP ?", "CAREER ACTIVE": "CARRIÈRE ACTIVE", "CONFIRM": "CONFIRMER",
    "All career HUD, economy, rentals, and penalties are paused while dreaming. Wake up to pick your save slot.": "Le HUD, l'économie, les locations et les amendes sont en pause en mode rêve. Réveillez-vous pour choisir une sauvegarde.",
    "Start a fresh Eifel career in this slot.": "Démarrer une nouvelle carrière dans l'Eifel.",
    "Dispatch": "Missions", "Race": "Courses", "Time Attack": "Contre-la-montre", "Dealership": "Concession",
    "Garage": "Garage", "Club & Finance": "Club & Finances", "Pit Stop": "Arrêt aux stands", "Eifel GPS": "GPS Eifel",
    "Settings": "Paramètres", "Career Log": "Journal", "No activity yet": "Aucune activité",
    "CAREER AUTOMATION": "AUTOMATISATION CARRIÈRE", "ACTIVE": "ACTIF", "RACE": "COURSE", "LIVE": "DIRECT", "DMG": "DÉGÂTS", "OIL": "HUILE",
    "NOW DRIVING": "VÉHICULE ACTUEL", "OWNED": "POSSÉDÉ", "RENTAL": "LOCATION", "NO VEHICLE": "AUCUN VÉHICULE",
    "No Active Vehicle": "Aucun véhicule actif", "Cargo": "Fret", "Damage": "Dégâts", "seat": "place", "seats": "places",
    "DRIVER & VEHICLE PROFILE": "PROFIL PILOTE & VÉHICULE", "▼ CLOSE": "▼ FERMER",
    "DRIVER VITALS & PROGRESSION": "VITAUX & PROGRESSION", "NUTRITION": "NUTRITION", "ENERGY": "ÉNERGIE",
    "Net Worth": "Patrimoine", "Active Debt": "Dettes actives", "Sponsor": "Sponsor", "License": "Licence",
    "ACTIVE VEHICLE": "VÉHICULE ACTIF", "FUEL TANK": "CARBURANT", "Variant": "Variante", "Trim": "Finition",
    "Insurance": "Assurance", "Cargo / Seats": "Fret / Places", "Car Odometer": "Compteur",
    "Oil & Brakes": "Huile & Freins", "Resale Value": "Valeur revente", "Workshop Spend": "Frais atelier",
    "THIS SESSION · EARNED VS SPENT": "SESSION · GAINS VS DÉPENSES",
    "Earned": "Gagné", "Spent": "Dépensé", "Session Net": "Net session", "Jobs Done": "Missions faites",
    "Fuel": "Carburant", "Repairs": "Réparations", "Fines": "Amendes", "Rentals": "Locations", "Other": "Autres",
    "CAREER STATISTICS": "STATISTIQUES CARRIÈRE", "Garage Fleet": "Flotte", "Owned Garages": "Garages possédés",
    "Total Distance": "Distance totale", "Time Driven": "Temps de conduite", "Lifetime Earned": "Gains totaux",
    "Contracts Done": "Contrats terminés", "Cars Delivered": "Voitures livrées", "Daily Races": "Courses du jour",
    "Time Trials": "Contre-la-montre", "Clean Ring Laps": "Tours propres Ring", "Eifel Landmarks": "Lieux de l'Eifel",
    "Blitzer Fines": "Amendes radar", "CAREER LEVELS & UNLOCKS": "NIVEAUX & DÉBLOCAGES",
    "ACHIEVEMENTS & MILESTONES": "SUCCÈS & JALONS", "UNLOCKED": "DÉBLOQUÉ", "NEXT": "SUIVANT", "LOCKED": "VERROUILLÉ", "DONE": "FAIT",
    // Insurance types
    "Liability": "Responsabilité Civile", "Full Cover": "Tous Risques", "Expired": "Expirée", "Track Exempt": "Circuit",
    "Track Only": "Circuit uniquement", "Client Cover": "Couverture client", "Team Cover": "Couverture équipe", "Rental Cover": "Couverture location",
    "Renew Liability": "Renouveler RC", "Upgrade Full Cover": "Passer Tous Risques", "Renew Full Cover": "Renouveler Tous Risques",
    "Buy Liability": "Prendre RC", "Buy Full Cover": "Prendre Tous Risques", "Auto-Renew": "Renouv. auto",
    // Dispatch
    "START YOUR SHIFT": "DÉMARRER VOTRE SERVICE", "SPECIAL CONTRACTS": "CONTRATS SPÉCIAUX", "MISSION LOG": "HISTORIQUE MISSIONS",
    "Cargo Delivery": "Livraison Fret", "Taxi Shift": "Service Taxi", "Ring Taxi": "Ring Taxi",
    "ON DUTY": "EN SERVICE", "Accept": "Accepter", "Decline": "Refuser", "End Shift": "Fin de service", "END SHIFT": "FIN DE SERVICE",
    "CANCEL": "ANNULER", "Wait": "Attendre", "Pickup": "Prise en charge", "Destination": "Destination", "Searching": "Recherche...",
    "Park stationary at pickup to load.": "Arrêtez-vous au point de départ pour charger.",
    "CARGO": "FRET", "TAXI": "TAXI", "RING TAXI": "RING TAXI", "CAR DELIVERY": "LIVRAISON AUTO", "PIT DELIVERY": "LIVRAISON STANDS", "RING COACH": "COACH RING",
    "SMALL CARGO": "PETIT FRET", "MEDIUM CARGO": "FRET MOYEN", "LARGE CARGO": "GRAND FRET",
    "FRAGILE": "FRAGILE", "URGENT": "URGENT", "STRICT": "STRICT", "DAREDEVIL": "CASSE-COU",
    "SIGHTSEEING": "TOURISME", "HOT LAP": "TOUR RAPIDE", "REGULAR": "STANDARD", "RARE": "RARE", "VIP": "VIP",
    "COMFORT": "CONFORT", "ADRENALINE": "ADRÉNALINE", "CAR": "VOITURE",
    "LOADING CARGO": "CHARGEMENT FRET", "UNLOADING CARGO": "DÉCHARGEMENT FRET",
    "BOARDING PASSENGER": "EMBARQUEMENT PASSAGER", "PASSENGER EXITING": "DESCENTE PASSAGER",
    "INSPECTING CAR": "INSPECTION VÉHICULE", "HANDOVER CHECK": "CONTRÔLE REMISE",
    "No other jobs available right now.": "Aucune autre mission disponible pour le moment.",
    // Popups & Receipts
    "SPEED CAMERA FINE": "AMENDE RADAR", "PAYMENT RECEIPT": "REÇU DE PAIEMENT", "FUEL RECEIPT": "REÇU CARBURANT",
    "DAMAGE EVALUATION": "ÉVALUATION DÉGÂTS", "PAINTSHOP PREVIEW": "APERÇU ATELIER", "REPAIR": "RÉPARATION",
    "HOTEL": "HÔTEL", "RESTAURANT": "RESTAURANT", "FUEL STATION": "STATION-SERVICE",
    "Dismiss": "Fermer", "Hide": "Masquer", "OK": "OK", "Got It": "Compris", "Hide Tips": "Masquer astuces",
    "Not At Fault": "Non responsable", "Pay Cash": "Payer comptant", "Balance": "Solde",
    "Front": "Avant", "Rear": "Arrière", "Left": "Gauche", "Right": "Droite", "Center": "Centre",
    "Base Fare:": "Tarif de base :", "Speed & Smooth Tips:": "Pourboires vitesse & confort :", "Penalties / Damage:": "Pénalités / Dégâts :",
    "Bank Loan Auto-Pay (25%):": "Remb. prêt auto (25%) :",
    // Race & TA
    "Eifel Sprints": "Sprints Eifel", "Daily Racing": "Courses du jour", "Results": "Résultats",
    "Eifel Stages": "Spéciales Eifel", "Recent Runs": "Runs récents", "Top Half": "Top 50%", "Podium": "Podium", "Win P1": "Victoire P1",
    // Dealership & Garage
    "All Vehicles": "Tous les véhicules", "Used Deals (DE Market)": "Occasions", "0.10 New Cars": "Nouveautés 0.10",
    "Starters (<= 25k€)": "Débutants (<= 25k€)", "Large Cargo": "Grand fret", "4+ Seats (VIP Taxi)": "4+ places (Taxi VIP)",
    "Daily Race Cars": "Voitures de course", "Search car...": "Chercher voiture...",
    "Vehicle": "Véhicule", "Price": "Prix", "Rent/m": "Loc/m", "BUY CASH": "ACHETER COMPTANT", "FINANCE (25% DOWN)": "CRÉDIT (25% APPORT)",
    "Fleet": "Flotte", "Garages": "Garages", "Collection": "Collection", "Owned Car": "Voiture", "Odo": "Compt.", "Oil": "Huile", "Dmg": "Dég.",
    "Drive": "Conduire", "Oil Service": "Vidange", "Sell": "Vendre", "Official Garage": "Garage officiel", "Slots": "Places", "State": "État",
    "BUY SELECTED OFFICIAL GARAGE": "ACHETER LE GARAGE SÉLECTIONNÉ", "Select an owned car above.": "Sélectionnez une voiture ci-dessus.",
    "All Cars": "Toutes", "Driven Only": "Conduites", "Not Driven Yet": "Jamais conduites", "Owned Only": "Possédées",
    // Club & Finance
    "Loans": "Prêts", "Sponsors": "Sponsors", "Licenses": "Licences",
    "PER-CAR INSURANCE (300 KM TERM · ADDITIVE RENEWAL)": "ASSURANCE PAR VÉHICULE (300 KM)",
    "TAKE CASH LOAN (25% AUTO-REPAID PER EARNING)": "PRENDRE UN PRÊT (25% REMB. AUTO)",
    "Reset Career Save": "Réinitialiser la carrière", "SCOUTED SPONSOR OFFERS": "OFFRES DE SPONSORS",
    "DMSB / FIA RACING LICENSES (MERIT + REGISTRATION FEE)": "LICENCES DMSB / FIA (MÉRITE + FRAIS)",
    // Pit Stop
    "Dining": "Repas", "Sleep": "Repos", "Road Snacks": "Snacks", "Hot Eifel Meal": "Repas chaud Eifel",
    "Owned Garage Rest & Meal": "Repos & repas garage perso", "FREE": "GRATUIT", "Hotel Standard Room": "Chambre standard",
    "Hotel am Ring Suite": "Suite Hôtel", "Power Nap": "Sieste rapide", "Standard Room": "Chambre standard", "Suite": "Suite",
    "Espresso": "Expresso", "Energy Drink": "Boisson énergisante", "Tank Full": "Plein fait", "STAY PARKED": "RESTER GARÉ", "RECOVERING": "RÉCUPÉRATION",
    // Eifel GPS
    "All Locations": "Tous les lieux", "Meeting Points": "Points de rencontre", "Restaurants": "Restaurants", "Hotels": "Hôtels",
    "Gas Stations": "Stations-service", "Landmarks & POIs": "Monuments & POI", "Search POI...": "Chercher un lieu...",
    "Location": "Lieu", "Type": "Type", "Area": "Zone", "Me": "Dist.",
    // Settings
    "CAREER SAVE & DREAMING": "SAUVEGARDE & MODE RÊVE", "LANGUAGE & UNITS": "LANGUE & UNITÉS",
    "Language": "Langue", "Units": "Unités", "AC EVO TELEMETRY": "TÉLÉMÉTRIE AC EVO",
    "Waiting for AC EVO...": "En attente d'AC EVO...", "AC EVO LOGS FOLDER": "DOSSIER LOGS AC EVO",
    "Save": "Enregistrer", "Auto": "Auto", "PHONE SIZE": "TAILLE DU TÉLÉPHONE", "Reset HUD": "Réinit. HUD",
    "Compact": "Compact", "Standard": "Standard", "Large": "Grand",
    "SPEED LIMIT SIGN POSITION": "POSITION PANNEAU VITESSE", "Horiz": "Horiz", "Vert": "Vert",
    "◀ Left": "◀ Gauche", "▲ Up": "▲ Haut", "▼ Down": "▼ Bas", "Right ▶": "Droite ▶",
    "HUD SAFEZONE MARGINS": "MARGES DU HUD", "TEXT SCALE": "TAILLE DU TEXTE",
    "DISPLAY & TIPS": "AFFICHAGE & ASTUCES", "Show Money, Level & Rating on Driving HUD": "Afficher argent, niveau & note sur le HUD",
    "Show icon in Windows Taskbar (off = Tray only)": "Afficher l'icône dans la barre des tâches Windows",
    "Show first-time tips": "Afficher les conseils", "Reset Tips": "Réinit. conseils", "Reset Warnings": "Réinit. alertes",
    "Auto-close overlay when AC EVO exits": "Fermer l'overlay à la fermeture d'AC EVO",
    "CONTROLS & LAUNCH": "COMMANDES & LANCEMENT", "Bind": "Assigner", "Create": "Créer", "Open": "Ouvrir", "Check": "Vérifier", "Update": "Mettre à jour",
    "Admin Control Panel": "Panneau Admin", "Save & Config Folder": "Dossier sauvegardes", "App Updates": "Mises à jour",
    "Desktop Shortcut": "Raccourci Bureau",
  },
  es: {
    "DREAMING": "SOÑANDO", "AWAKE": "DESPIERTO", "SWITCH": "CAMBIAR", "HUD": "HUD", "HUD Off": "HUD Off",
    "WAKE UP": "DESPERTAR", "SELECT SAVE SLOT": "ELEGIR PARTIDA", "Back": "Atrás",
    "Return to Dreaming": "Volver a soñar", "Pause HUD, economy & penalties": "Pausar HUD, economía y multas",
    "Change Save Slot": "Cambiar partida", "Switch, rename, copy or manage 3 slots": "Gestionar, renombrar o copiar las 3 partidas",
    "Use \"It Was All a Dream\" Token": "Usar ficha «Todo fue un sueño»",
    "Load": "Cargar", "Rename": "Renombrar", "Copy": "Copiar", "Reset": "Reiniciar", "Delete": "Eliminar",
    "New Career": "Nueva carrera", "Cancel": "Cancelar", "Confirm": "Confirmar", "Close": "Cerrar",
    "CLOSE EVO-RP?": "¿CERRAR EVO-RP?", "CAREER ACTIVE": "CARRERA ACTIVA", "CONFIRM": "CONFIRMAR",
    "All career HUD, economy, rentals, and penalties are paused while dreaming. Wake up to pick your save slot.": "El HUD, la economía, los alquileres y las multas se pausan al soñar. Despierta para elegir partida.",
    "Start a fresh Eifel career in this slot.": "Inicia una nueva carrera en el Eifel en esta ranura.",
    "Dispatch": "Encargos", "Race": "Carreras", "Time Attack": "Contrarreloj", "Dealership": "Concesionario",
    "Garage": "Garaje", "Club & Finance": "Club y Finanzas", "Pit Stop": "Boxes", "Eifel GPS": "GPS Eifel",
    "Settings": "Ajustes", "Career Log": "Historial", "No activity yet": "Sin actividad aún",
    "CAREER AUTOMATION": "AUTOMATIZACIÓN", "ACTIVE": "ACTIVO", "RACE": "CARRERA", "LIVE": "EN VIVO", "DMG": "DAÑO", "OIL": "ACEITE",
    "NOW DRIVING": "CONDUCIENDO", "OWNED": "PROPIO", "RENTAL": "ALQUILER", "NO VEHICLE": "SIN VEHÍCULO",
    "No Active Vehicle": "Sin vehículo activo", "Cargo": "Carga", "Damage": "Daño", "seat": "plaza", "seats": "plazas",
    "DRIVER & VEHICLE PROFILE": "PERFIL PILOTO Y VEHÍCULO", "▼ CLOSE": "▼ CERRAR",
    "DRIVER VITALS & PROGRESSION": "VITALES Y PROGRESIÓN", "NUTRITION": "NUTRICIÓN", "ENERGY": "ENERGÍA",
    "Net Worth": "Patrimonio", "Active Debt": "Deuda activa", "Sponsor": "Patrocinador", "License": "Licencia",
    "ACTIVE VEHICLE": "VEHÍCULO ACTIVO", "FUEL TANK": "DEPÓSITO", "Variant": "Variante", "Trim": "Acabado",
    "Insurance": "Seguro", "Cargo / Seats": "Carga / Plazas", "Car Odometer": "Odómetro",
    "Oil & Brakes": "Aceite y Frenos", "Resale Value": "Valor reventa", "Workshop Spend": "Gasto taller",
    "THIS SESSION · EARNED VS SPENT": "SESIÓN · GANADO VS GASTADO",
    "Earned": "Ganado", "Spent": "Gastado", "Session Net": "Neto sesión", "Jobs Done": "Trabajos",
    "Fuel": "Combustible", "Repairs": "Reparaciones", "Fines": "Multas", "Rentals": "Alquileres", "Other": "Otros",
    "CAREER STATISTICS": "ESTADÍSTICAS DE CARRERA", "Garage Fleet": "Flota", "Owned Garages": "Garajes propios",
    "Total Distance": "Distancia total", "Time Driven": "Tiempo conducido", "Lifetime Earned": "Total ganado",
    "Contracts Done": "Contratos", "Cars Delivered": "Coches entregados", "Daily Races": "Carreras diarias",
    "Time Trials": "Contrarrelojes", "Clean Ring Laps": "Vueltas limpias Ring", "Eifel Landmarks": "Lugares del Eifel",
    "Blitzer Fines": "Multas radar", "CAREER LEVELS & UNLOCKS": "NIVELES Y DESBLOQUEOS",
    "ACHIEVEMENTS & MILESTONES": "LOGROS E HITOS", "UNLOCKED": "DESBLOQUEADO", "NEXT": "SIGUIENTE", "LOCKED": "BLOQUEADO", "DONE": "HECHO",
    // Insurance types
    "Liability": "Terceros", "Full Cover": "Todo Riesgo", "Expired": "Caducado", "Track Exempt": "Circuito",
    "Track Only": "Solo circuito", "Client Cover": "Seguro cliente", "Team Cover": "Seguro equipo", "Rental Cover": "Seguro alquiler",
    "Renew Liability": "Renovar Terceros", "Upgrade Full Cover": "Subir a Todo Riesgo", "Renew Full Cover": "Renovar Todo Riesgo",
    "Buy Liability": "Comprar Terceros", "Buy Full Cover": "Comprar Todo Riesgo", "Auto-Renew": "Auto-renovar",
    // Dispatch
    "START YOUR SHIFT": "INICIAR TURNO", "SPECIAL CONTRACTS": "CONTRATOS ESPECIALES", "MISSION LOG": "REGISTRO MISIONES",
    "Cargo Delivery": "Reparto de Carga", "Taxi Shift": "Turno Taxi", "Ring Taxi": "Ring Taxi",
    "ON DUTY": "EN SERVICIO", "Accept": "Aceptar", "Decline": "Rechazar", "End Shift": "Fin turno", "END SHIFT": "FIN TURNO",
    "CANCEL": "CANCELAR", "Wait": "Esperar", "Pickup": "Recogida", "Destination": "Destino", "Searching": "Buscando...",
    "Park stationary at pickup to load.": "Detente en el punto de recogida para cargar.",
    "CARGO": "CARGA", "TAXI": "TAXI", "RING TAXI": "RING TAXI", "CAR DELIVERY": "ENTREGA COCHE", "PIT DELIVERY": "ENTREGA BOXES", "RING COACH": "COACH RING",
    "SMALL CARGO": "CARGA PEQUEÑA", "MEDIUM CARGO": "CARGA MEDIA", "LARGE CARGO": "CARGA GRANDE",
    "FRAGILE": "FRÁGIL", "URGENT": "URGENTE", "STRICT": "ESTRICTO", "DAREDEVIL": "TEMERARIO",
    "SIGHTSEEING": "TURISMO", "HOT LAP": "VUELTA RÁPIDA", "REGULAR": "NORMAL", "RARE": "RARO", "VIP": "VIP",
    "COMFORT": "CONFORT", "ADRENALINE": "ADRENALINA", "CAR": "COCHE",
    "LOADING CARGO": "CARGANDO PAQUETE", "UNLOADING CARGO": "DESCARGANDO PAQUETE",
    "BOARDING PASSENGER": "SUBIENDO PASAJERO", "PASSENGER EXITING": "BAJANDO PASAJERO",
    "INSPECTING CAR": "INSPECCIONANDO COCHE", "HANDOVER CHECK": "REVISIÓN ENTREGA",
    "No other jobs available right now.": "No hay más trabajos disponibles ahora.",
    // Popups & Receipts
    "SPEED CAMERA FINE": "MULTA DE RADAR", "PAYMENT RECEIPT": "RECIBO DE PAGO", "FUEL RECEIPT": "RECIBO COMBUSTIBLE",
    "DAMAGE EVALUATION": "EVALUACIÓN DE DAÑOS", "PAINTSHOP PREVIEW": "VISTA PREVIA TALLER", "REPAIR": "REPARACIÓN",
    "HOTEL": "HOTEL", "RESTAURANT": "RESTAURANTE", "FUEL STATION": "GASOLINERA",
    "Dismiss": "Cerrar", "Hide": "Ocultar", "OK": "OK", "Got It": "Entendido", "Hide Tips": "Ocultar consejos",
    "Not At Fault": "No culpable", "Pay Cash": "Pagar efectivo", "Balance": "Saldo",
    "Front": "Frontal", "Rear": "Trasera", "Left": "Izquierda", "Right": "Derecha", "Center": "Centro",
    "Base Fare:": "Tarifa base:", "Speed & Smooth Tips:": "Propinas rapidez y suavidad:", "Penalties / Damage:": "Penalizaciones / Daño:",
    "Bank Loan Auto-Pay (25%):": "Pago auto préstamo (25%):",
    // Race & TA
    "Eifel Sprints": "Sprints Eifel", "Daily Racing": "Carreras diarias", "Results": "Resultados",
    "Eifel Stages": "Tramos Eifel", "Recent Runs": "Intentos recientes", "Top Half": "Mitad sup.", "Podium": "Podio", "Win P1": "Victoria P1",
    // Dealership & Garage
    "All Vehicles": "Todos los vehículos", "Used Deals (DE Market)": "Segunda mano", "0.10 New Cars": "Nuevos 0.10",
    "Starters (<= 25k€)": "Iniciales (<= 25k€)", "Large Cargo": "Carga grande", "4+ Seats (VIP Taxi)": "4+ plazas (Taxi VIP)",
    "Daily Race Cars": "Coches de carrera", "Search car...": "Buscar coche...",
    "Vehicle": "Vehículo", "Price": "Precio", "Rent/m": "Alq/m", "BUY CASH": "COMPRAR CONTADO", "FINANCE (25% DOWN)": "FINANCIAR (25%)",
    "Fleet": "Flota", "Garages": "Garajes", "Collection": "Colección", "Owned Car": "Coche", "Odo": "Km", "Oil": "Aceite", "Dmg": "Daño",
    "Drive": "Conducir", "Oil Service": "Revisión", "Sell": "Vender", "Official Garage": "Garaje oficial", "Slots": "Plazas", "State": "Estado",
    "BUY SELECTED OFFICIAL GARAGE": "COMPRAR GARAJE SELECCIONADO", "Select an owned car above.": "Selecciona un coche propio arriba.",
    "All Cars": "Todos", "Driven Only": "Conducidos", "Not Driven Yet": "Sin conducir", "Owned Only": "Propios",
    // Club & Finance
    "Loans": "Préstamos", "Sponsors": "Patrocinadores", "Licenses": "Licencias",
    "PER-CAR INSURANCE (300 KM TERM · ADDITIVE RENEWAL)": "SEGURO POR COCHE (300 KM)",
    "TAKE CASH LOAN (25% AUTO-REPAID PER EARNING)": "PEDIR PRÉSTAMO (25% PAGO AUTO)",
    "Reset Career Save": "Reiniciar carrera", "SCOUTED SPONSOR OFFERS": "OFERTAS DE PATROCINIO",
    "DMSB / FIA RACING LICENSES (MERIT + REGISTRATION FEE)": "LICENCIAS DMSB / FIA (MÉRITO + TASA)",
    // Pit Stop
    "Dining": "Comida", "Sleep": "Descanso", "Road Snacks": "Snacks", "Hot Eifel Meal": "Comida caliente Eifel",
    "Owned Garage Rest & Meal": "Descanso gratis en garaje", "FREE": "GRATIS", "Hotel Standard Room": "Habitación estándar",
    "Hotel am Ring Suite": "Suite de Hotel", "Power Nap": "Siesta rápida", "Standard Room": "Habitación estándar", "Suite": "Suite",
    "Espresso": "Espresso", "Energy Drink": "Bebida energética", "Tank Full": "Depósito lleno", "STAY PARKED": "NO TE MUEVAS", "RECOVERING": "RECUPERANDO",
    // Eifel GPS
    "All Locations": "Todos los lugares", "Meeting Points": "Puntos de encuentro", "Restaurants": "Restaurantes", "Hotels": "Hoteles",
    "Gas Stations": "Gasolineras", "Landmarks & POIs": "Lugares y POI", "Search POI...": "Buscar lugar...",
    "Location": "Lugar", "Type": "Tipo", "Area": "Zona", "Me": "Dist.",
    // Settings
    "CAREER SAVE & DREAMING": "GUARDADO Y MODO SUEÑO", "LANGUAGE & UNITS": "IDIOMA Y UNIDADES",
    "Language": "Idioma", "Units": "Unidades", "AC EVO TELEMETRY": "TELEMETRÍA AC EVO",
    "Waiting for AC EVO...": "Esperando AC EVO...", "AC EVO LOGS FOLDER": "CARPETA LOGS AC EVO",
    "Save": "Guardar", "Auto": "Auto", "PHONE SIZE": "TAMAÑO DEL TELÉFONO", "Reset HUD": "Reiniciar HUD",
    "Compact": "Compacto", "Standard": "Estándar", "Large": "Grande",
    "SPEED LIMIT SIGN POSITION": "POSICIÓN SEÑAL VELOCIDAD", "Horiz": "Horiz", "Vert": "Vert",
    "◀ Left": "◀ Izq.", "▲ Up": "▲ Arriba", "▼ Down": "▼ Abajo", "Right ▶": "Der. ▶",
    "HUD SAFEZONE MARGINS": "MÁRGENES DEL HUD", "TEXT SCALE": "ESCALA DE TEXTO",
    "DISPLAY & TIPS": "PANTALLA Y CONSEJOS", "Show Money, Level & Rating on Driving HUD": "Mostrar dinero, nivel y nota en el HUD",
    "Show icon in Windows Taskbar (off = Tray only)": "Mostrar icono en la barra de tareas de Windows",
    "Show first-time tips": "Mostrar consejos iniciales", "Reset Tips": "Reiniciar consejos", "Reset Warnings": "Reiniciar avisos",
    "Auto-close overlay when AC EVO exits": "Cerrar overlay automáticamente al salir de AC EVO",
    "CONTROLS & LAUNCH": "CONTROLES Y ARRANQUE", "Bind": "Asignar", "Create": "Crear", "Open": "Abrir", "Check": "Comprobar", "Update": "Actualizar",
    "Admin Control Panel": "Panel Admin", "Save & Config Folder": "Carpeta de guardado", "App Updates": "Actualizaciones",
    "Desktop Shortcut": "Acceso directo",
  },
  it: {
    "DREAMING": "SOGNANDO", "AWAKE": "SVEGLIO", "SWITCH": "CAMBIA", "HUD": "HUD", "HUD Off": "HUD Off",
    "WAKE UP": "SVEGLIATI", "SELECT SAVE SLOT": "SCEGLI SALVATAGGIO", "Back": "Indietro",
    "Return to Dreaming": "Torna a sognare", "Pause HUD, economy & penalties": "Metti in pausa HUD, economia e multe",
    "Change Save Slot": "Cambia salvataggio", "Switch, rename, copy or manage 3 slots": "Gestisci, rinomina o copia i 3 slot",
    "Use \"It Was All a Dream\" Token": "Usa gettone «Era solo un sogno»",
    "Load": "Carica", "Rename": "Rinomina", "Copy": "Copia", "Reset": "Reimposta", "Delete": "Elimina",
    "New Career": "Nuova carriera", "Cancel": "Annulla", "Confirm": "Conferma", "Close": "Chiudi",
    "CLOSE EVO-RP?": "CHIUDERE EVO-RP?", "CAREER ACTIVE": "CARRIERA ATTIVA", "CONFIRM": "CONFERMA",
    "All career HUD, economy, rentals, and penalties are paused while dreaming. Wake up to pick your save slot.": "HUD, economia, noleggi e multe sono in pausa mentre sogni. Svegliati per scegliere uno slot.",
    "Start a fresh Eifel career in this slot.": "Inizia una nuova carriera nell'Eifel in questo slot.",
    "Dispatch": "Incarichi", "Race": "Gare", "Time Attack": "Time Attack", "Dealership": "Concessionaria",
    "Garage": "Garage", "Club & Finance": "Club e Finanza", "Pit Stop": "Pit Stop", "Eifel GPS": "GPS Eifel",
    "Settings": "Impostazioni", "Career Log": "Registro", "No activity yet": "Nessuna attività",
    "CAREER AUTOMATION": "AUTOMAZIONE CARRIERA", "ACTIVE": "ATTIVO", "RACE": "GARA", "LIVE": "LIVE", "DMG": "DANNI", "OIL": "OLIO",
    "NOW DRIVING": "ALLA GUIDA", "OWNED": "DI PROPRIETÀ", "RENTAL": "NOLEGGIO", "NO VEHICLE": "NESSUN VEICOLO",
    "No Active Vehicle": "Nessun veicolo attivo", "Cargo": "Carico", "Damage": "Danni", "seat": "posto", "seats": "posti",
    "DRIVER & VEHICLE PROFILE": "PROFILO PILOTA E VEICOLO", "▼ CLOSE": "▼ CHIUDI",
    "DRIVER VITALS & PROGRESSION": "PARAMETRI VITALI E PROGRESSI", "NUTRITION": "NUTRIZIONE", "ENERGY": "ENERGIA",
    "Net Worth": "Patrimonio", "Active Debt": "Debiti attivi", "Sponsor": "Sponsor", "License": "Licenza",
    "ACTIVE VEHICLE": "VEICOLO ATTIVO", "FUEL TANK": "SERBATOIO", "Variant": "Variante", "Trim": "Allestimento",
    "Insurance": "Assicurazione", "Cargo / Seats": "Carico / Posti", "Car Odometer": "Contachilometri",
    "Oil & Brakes": "Olio e Freni", "Resale Value": "Valore rivendita", "Workshop Spend": "Spese officina",
    "THIS SESSION · EARNED VS SPENT": "SESSIONE · GUADAGNI VS SPESE",
    "Earned": "Guadagnato", "Spent": "Speso", "Session Net": "Netto sessione", "Jobs Done": "Lavori svolti",
    "Fuel": "Carburante", "Repairs": "Riparazioni", "Fines": "Multe", "Rentals": "Noleggi", "Other": "Altro",
    "CAREER STATISTICS": "STATISTICHE CARRIERA", "Garage Fleet": "Flotta", "Owned Garages": "Garage posseduti",
    "Total Distance": "Distanza totale", "Time Driven": "Tempo di guida", "Lifetime Earned": "Guadagni totali",
    "Contracts Done": "Contratti completati", "Cars Delivered": "Auto consegnate", "Daily Races": "Gare giornaliere",
    "Time Trials": "Prove a tempo", "Clean Ring Laps": "Giri puliti Ring", "Eifel Landmarks": "Luoghi dell'Eifel",
    "Blitzer Fines": "Multe autovelox", "CAREER LEVELS & UNLOCKS": "LIVELLI E SBLOCCHI",
    "ACHIEVEMENTS & MILESTONES": "OBIETTIVI E TRAGUARDI", "UNLOCKED": "SBLOCCATO", "NEXT": "PROSSIMO", "LOCKED": "BLOCCATO", "DONE": "FATTO",
    // Insurance types
    "Liability": "RC Auto", "Full Cover": "Kasko", "Expired": "Scaduta", "Track Exempt": "Pista",
    "Track Only": "Solo pista", "Client Cover": "Copertura cliente", "Team Cover": "Copertura team", "Rental Cover": "Copertura noleggio",
    "Renew Liability": "Rinnova RC Auto", "Upgrade Full Cover": "Passa a Kasko", "Renew Full Cover": "Rinnova Kasko",
    "Buy Liability": "Acquista RC Auto", "Buy Full Cover": "Acquista Kasko", "Auto-Renew": "Rinnovo auto",
    // Dispatch
    "START YOUR SHIFT": "INIZIA TURNO", "SPECIAL CONTRACTS": "CONTRATTI SPECIALI", "MISSION LOG": "REGISTRO MISSIONI",
    "Cargo Delivery": "Consegna Merci", "Taxi Shift": "Turno Taxi", "Ring Taxi": "Ring Taxi",
    "ON DUTY": "IN SERVIZIO", "Accept": "Accetta", "Decline": "Rifiuta", "End Shift": "Fine turno", "END SHIFT": "FINE TURNO",
    "CANCEL": "ANNULLA", "Wait": "Attendi", "Pickup": "Ritiro", "Destination": "Destinazione", "Searching": "Ricerca...",
    "Park stationary at pickup to load.": "Fermati al punto di ritiro per caricare.",
    "CARGO": "CARICO", "TAXI": "TAXI", "RING TAXI": "RING TAXI", "CAR DELIVERY": "CONSEGNA AUTO", "PIT DELIVERY": "CONSEGNA BOX", "RING COACH": "COACH RING",
    "SMALL CARGO": "CARICO PICCOLO", "MEDIUM CARGO": "CARICO MEDIO", "LARGE CARGO": "CARICO GRANDE",
    "FRAGILE": "FRAGILE", "URGENT": "URGENTE", "STRICT": "RIGOROSO", "DAREDEVIL": "SPERICOLATO",
    "SIGHTSEEING": "PANORAMICO", "HOT LAP": "GIRO VELOCE", "REGULAR": "STANDARD", "RARE": "RARO", "VIP": "VIP",
    "COMFORT": "COMFORT", "ADRENALINE": "ADRENALINA", "CAR": "AUTO",
    "LOADING CARGO": "CARICO MERCE", "UNLOADING CARGO": "SCARICO MERCE",
    "BOARDING PASSENGER": "PASSEGGERO A BORDO", "PASSENGER EXITING": "PASSEGGERO SCENDE",
    "INSPECTING CAR": "ISPEZIONE AUTO", "HANDOVER CHECK": "CONTROLLO CONSEGNA",
    "No other jobs available right now.": "Nessun altro incarico disponibile al momento.",
    // Popups & Receipts
    "SPEED CAMERA FINE": "MULTA AUTOVELOX", "PAYMENT RECEIPT": "RICEVUTA DI PAGAMENTO", "FUEL RECEIPT": "RICEVUTA CARBURANTE",
    "DAMAGE EVALUATION": "VALUTAZIONE DANNI", "PAINTSHOP PREVIEW": "ANTEPRIMA OFFICINA", "REPAIR": "RIPARAZIONE",
    "HOTEL": "HOTEL", "RESTAURANT": "RISTORANTE", "FUEL STATION": "STAZIONE DI SERVIZIO",
    "Dismiss": "Chiudi", "Hide": "Nascondi", "OK": "OK", "Got It": "Capito", "Hide Tips": "Nascondi consigli",
    "Not At Fault": "Non colpevole", "Pay Cash": "Paga contanti", "Balance": "Saldo",
    "Front": "Anteriore", "Rear": "Posteriore", "Left": "Sinistra", "Right": "Destra", "Center": "Centro",
    "Base Fare:": "Tariffa base:", "Speed & Smooth Tips:": "Mance velocità e guida:", "Penalties / Damage:": "Penalità / Danni:",
    "Bank Loan Auto-Pay (25%):": "Rimborso prestito (25%):",
    // Race & TA
    "Eifel Sprints": "Sprint Eifel", "Daily Racing": "Gare giornaliere", "Results": "Risultati",
    "Eifel Stages": "Tappe Eifel", "Recent Runs": "Sessioni recenti", "Top Half": "Metà sup.", "Podium": "Podio", "Win P1": "Vittoria P1",
    // Dealership & Garage
    "All Vehicles": "Tutti i veicoli", "Used Deals (DE Market)": "Usato garantito", "0.10 New Cars": "Novità 0.10",
    "Starters (<= 25k€)": "Base (<= 25k€)", "Large Cargo": "Carico grande", "4+ Seats (VIP Taxi)": "4+ posti (Taxi VIP)",
    "Daily Race Cars": "Auto da gara", "Search car...": "Cerca auto...",
    "Vehicle": "Veicolo", "Price": "Prezzo", "Rent/m": "Nol/m", "BUY CASH": "COMPRA CONTANTI", "FINANCE (25% DOWN)": "FINANZIA (25%)",
    "Fleet": "Flotta", "Garages": "Garage", "Collection": "Collezione", "Owned Car": "Auto", "Odo": "Km", "Oil": "Olio", "Dmg": "Danni",
    "Drive": "Guida", "Oil Service": "Tagliando", "Sell": "Vendi", "Official Garage": "Garage ufficiale", "Slots": "Posti", "State": "Stato",
    "BUY SELECTED OFFICIAL GARAGE": "ACQUISTA GARAGE SELEZIONATO", "Select an owned car above.": "Seleziona un'auto di proprietà sopra.",
    "All Cars": "Tutte", "Driven Only": "Guidate", "Not Driven Yet": "Mai guidate", "Owned Only": "Di proprietà",
    // Club & Finance
    "Loans": "Prestiti", "Sponsors": "Sponsor", "Licenses": "Licenze",
    "PER-CAR INSURANCE (300 KM TERM · ADDITIVE RENEWAL)": "ASSICURAZIONE AUTO (300 KM)",
    "TAKE CASH LOAN (25% AUTO-REPAID PER EARNING)": "RICHIEDI PRESTITO (25% RIMB. AUTO)",
    "Reset Career Save": "Reimposta carriera", "SCOUTED SPONSOR OFFERS": "OFFERTE SPONSOR",
    "DMSB / FIA RACING LICENSES (MERIT + REGISTRATION FEE)": "LICENZE DMSB / FIA (MERITO + TASSA)",
    // Pit Stop
    "Dining": "Ristoro", "Sleep": "Riposo", "Road Snacks": "Snack", "Hot Eifel Meal": "Pasto caldo Eifel",
    "Owned Garage Rest & Meal": "Riposo e pasto gratis in garage", "FREE": "GRATIS", "Hotel Standard Room": "Camera standard",
    "Hotel am Ring Suite": "Suite Hotel", "Power Nap": "Riposino", "Standard Room": "Camera standard", "Suite": "Suite",
    "Espresso": "Espresso", "Energy Drink": "Bevanda energetica", "Tank Full": "Pieno", "STAY PARKED": "RESTA FERMO", "RECOVERING": "RECUPERO",
    // Eifel GPS
    "All Locations": "Tutti i luoghi", "Meeting Points": "Punti d'incontro", "Restaurants": "Ristoranti", "Hotels": "Hotel",
    "Gas Stations": "Benzinai", "Landmarks & POIs": "Luoghi e POI", "Search POI...": "Cerca luogo...",
    "Location": "Luogo", "Type": "Tipo", "Area": "Zona", "Me": "Dist.",
    // Settings
    "CAREER SAVE & DREAMING": "SALVATAGGIO E SOGNO", "LANGUAGE & UNITS": "LINGUA E UNITÀ",
    "Language": "Lingua", "Units": "Unità", "AC EVO TELEMETRY": "TELEMETRIA AC EVO",
    "Waiting for AC EVO...": "In attesa di AC EVO...", "AC EVO LOGS FOLDER": "CARTELLA LOG AC EVO",
    "Save": "Salva", "Auto": "Auto", "PHONE SIZE": "DIMENSIONE TELEFONO", "Reset HUD": "Reimposta HUD",
    "Compact": "Compatto", "Standard": "Standard", "Large": "Grande",
    "SPEED LIMIT SIGN POSITION": "POSIZIONE SEGNALE VELOCITÀ", "Horiz": "Orizz", "Vert": "Vert",
    "◀ Left": "◀ Sin.", "▲ Up": "▲ Su", "▼ Down": "▼ Giù", "Right ▶": "Des. ▶",
    "HUD SAFEZONE MARGINS": "MARGINI HUD", "TEXT SCALE": "DIMENSIONE TESTO",
    "DISPLAY & TIPS": "SCHERMO E CONSIGLI", "Show Money, Level & Rating on Driving HUD": "Mostra soldi, livello e voto sull'HUD",
    "Show icon in Windows Taskbar (off = Tray only)": "Mostra icona nella barra applicazioni Windows",
    "Show first-time tips": "Mostra consigli iniziali", "Reset Tips": "Reimposta consigli", "Reset Warnings": "Reimposta avvisi",
    "Auto-close overlay when AC EVO exits": "Chiudi automaticamente all'uscita di AC EVO",
    "CONTROLS & LAUNCH": "COMANDI E AVVIO", "Bind": "Assegna", "Create": "Crea", "Open": "Apri", "Check": "Controlla", "Update": "Aggiorna",
    "Admin Control Panel": "Pannello Admin", "Save & Config Folder": "Cartella salvataggi", "App Updates": "Aggiornamenti",
    "Desktop Shortcut": "Collegamento Desktop",
  }
};

// Build fast case-insensitive lookup maps per language
const _I18N_CI = {};
for (const [lg, map] of Object.entries(I18N)) {
  const ci = {};
  for (const [k, v] of Object.entries(map)) ci[k.toLowerCase()] = v;
  _I18N_CI[lg] = ci;
}

function tr(text) {
  if (text == null) return '';
  let s = String(text);
  const lg = window.UI_LANG || 'en';
  if (lg !== 'en' && I18N[lg]) {
    const trimmed = s.trim();
    if (I18N[lg][trimmed]) {
      s = s.replace(trimmed, I18N[lg][trimmed]);
    } else if (_I18N_CI[lg][trimmed.toLowerCase()]) {
      let rep = _I18N_CI[lg][trimmed.toLowerCase()];
      if (trimmed === trimmed.toUpperCase() && trimmed.length > 2) rep = rep.toUpperCase();
      s = s.replace(trimmed, rep);
    } else {
      // Translate leading known prefixes like "HOTEL: Hotel am Ring" or "SPEED CAMERA FINE · -120 €" or "Pickup 1.2 km · ..."
      const prefixRe = /^(SPEED CAMERA FINE|PAYMENT RECEIPT|FUEL RECEIPT|DAMAGE EVALUATION|PAINTSHOP PREVIEW|FUEL STATION|RESTAURANT|HOTEL|REPAIR|ON DUTY|Pickup|Balance|Cargo|Damage|Liability|Full Cover|Expired|Track Exempt|Track Only|Power Nap|Standard Room|Suite|Espresso|Road Snacks|Hot Eifel Meal|Energy Drink|Tank Full|Front|Rear|Left|Right|Center)\b/i;
      const m = trimmed.match(prefixRe);
      if (m) {
        const hit = _I18N_CI[lg][m[1].toLowerCase()];
        if (hit) {
          const outHit = (m[1] === m[1].toUpperCase() && m[1].length > 2) ? hit.toUpperCase() : hit;
          s = s.replace(m[1], outHit);
        }
      }
      // Translate inline insurance terms safely
      for (const term of ['Full Cover', 'Liability', 'Track Exempt', 'Expired']) {
        if (s.includes(term) && I18N[lg][term]) {
          s = s.split(term).join(I18N[lg][term]);
        }
      }
    }
  }
  return convertUnitsText(s);
}

// Keep original English text on static DOM nodes so switching EN <-> DE <-> FR <-> ES <-> IT works losslessly!
function _translateTextNode(node) {
  if (!node || node.nodeType !== 3) return;
  const p = node.parentElement;
  if (!p) return;
  if (p.closest('.no-i18n, code, script, style, .car-footer-name, .prof-veh-name, .coll-name, .ins-car-name, .dream-slot-name, .gps-hud-name')) return;
  if (node._i18nOrig === undefined) {
    const raw = node.nodeValue || '';
    if (!raw.trim()) return;
    node._i18nOrig = raw;
  }
  const orig = node._i18nOrig;
  const trimmed = orig.trim();
  if (!trimmed) return;
  const lg = window.UI_LANG || 'en';
  let out = orig;
  if (lg !== 'en' && I18N[lg]) {
    if (I18N[lg][trimmed]) {
      out = orig.replace(trimmed, I18N[lg][trimmed]);
    } else if (_I18N_CI[lg][trimmed.toLowerCase()]) {
      let rep = _I18N_CI[lg][trimmed.toLowerCase()];
      if (trimmed === trimmed.toUpperCase() && trimmed.length > 2) rep = rep.toUpperCase();
      out = orig.replace(trimmed, rep);
    } else {
      out = tr(orig);
    }
  } else {
    out = convertUnitsText(orig);
  }
  if (node.nodeValue !== out) node.nodeValue = out;
}

function applyI18nToContainer(root) {
  if (!root) return;
  // Translate static placeholders & select options
  root.querySelectorAll('input[placeholder]').forEach(inp => {
    if (inp._i18nPh === undefined) inp._i18nPh = inp.placeholder;
    const t = tr(inp._i18nPh);
    if (inp.placeholder !== t) inp.placeholder = t;
  });
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
  let n;
  while ((n = walker.nextNode())) {
    _translateTextNode(n);
  }
}

function setLanguageAndUnit(lang, unit) {
  const newLang = ['en', 'de', 'fr', 'es', 'it'].includes(String(lang || 'en').toLowerCase()) ? String(lang).toLowerCase() : 'en';
  const newUnit = String(unit || 'km').toLowerCase() === 'mi' ? 'mi' : 'km';
  const changed = (newLang !== window.UI_LANG || newUnit !== window.UI_UNIT);
  window.UI_LANG = newLang;
  window.UI_UNIT = newUnit;
  if (changed) {
    // Clear cached innerHTML keys so dynamic areas re-render fresh in the new language/unit
    if (typeof CACHE !== 'undefined' && CACHE) {
      for (const k of Object.keys(CACHE)) delete CACHE[k];
    }
    if (typeof LAST_POPUP_HTML !== 'undefined') LAST_POPUP_HTML = '';
    applyI18nToContainer(document.body);
  }
  return changed;
}
