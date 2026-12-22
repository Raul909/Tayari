"""
Human-written safety actions, one set per hazard.

These are the fallback that runs when the LLM is unavailable — a rate limit, a
Groq outage, a cold start with no key configured. That makes them the most
safety-critical text in the repository, because they are what a person reads at
precisely the moment the clever machinery has failed.

They are therefore written to a stricter standard than the LLM prompt asks for:
every action starts with a verb, is doable in the next day or two with whatever
is already to hand, and is specific enough to act on without further
instruction. "Stay informed" and "remain vigilant" appear nowhere, because
they tell a person nothing they can do.

Each hazard has a routine set (what to arrange before anything happens) and an
elevated set (what to do because something is happening). EXTREME prepends a
single leave-now instruction, since at that level the only decision that matters
is whether to stay.
"""

from app.models.hazards import HazardType
from app.models.schemas import RiskLevel, UserRole

# What to do when the hazard is not currently elevated — preparation that pays
# for itself the one time it is needed.
ROUTINE_ACTIONS: dict[HazardType, list[str]] = {
    HazardType.EARTHQUAKE: [
        "Find the safest spot in each room you use — under a solid table, or against an interior wall away from windows",
        "Move heavy objects off high shelves and secure tall furniture to the wall",
        "Keep sturdy shoes and a torch where you can reach them from your bed in the dark",
        "Agree one out-of-town contact everyone in the family checks in with, since local phone lines fail first",
    ],
    HazardType.TSUNAMI: [
        "Walk your route to high ground or a tall solid building once, so you know it in the dark",
        "Treat strong shaking near the coast as the warning itself — do not wait for an official alert or for the sea to withdraw",
        "Agree a meeting point inland where your household will gather without going back for each other",
        "Keep documents and medicine in one bag you can carry while running",
    ],
    HazardType.VOLCANO: [
        "Find out which evacuation zone you live in and which route leaves it",
        "Keep dust masks (N95 or better) and eye protection for ashfall — ordinary cloth does not filter ash",
        "Store water covered; ash contaminates open tanks and blocks filters",
        "Keep vehicles fuelled, since fuel stations close early in an evacuation",
    ],
    HazardType.FLOOD: [
        "Find out whether your home sits above or below the level the river reached in its worst recent flood",
        "Keep documents, cash and medicine in a waterproof bag on a high shelf",
        "Agree where livestock and equipment go, and who moves them",
        "Identify the route to high ground that does not cross a river or low bridge",
    ],
    HazardType.CYCLONE: [
        "Check the roof for loose sheets and fixings before the season, not during the storm",
        "Identify the strongest room in the house — small, no windows, load-bearing walls",
        "Keep a week of drinking water and any medicine that cannot be replaced quickly",
        "Trim branches that would fall on the house or on power lines",
    ],
    HazardType.EXTREME_HEAT: [
        "Work out which room stays coolest and plan to spend the hottest hours there",
        "Arrange to check on anyone elderly, unwell or living alone during a hot spell",
        "Keep more drinking water than you think you need, and start drinking before you feel thirsty",
        "Shift heavy outdoor work to early morning when a hot spell is forecast",
    ],
    HazardType.WILDFIRE: [
        "Clear dry vegetation, leaves and firewood from within 10 metres of buildings",
        "Decide now what you would take and where you would go, and tell everyone in the household",
        "Keep a hose or water store that works without mains electricity",
        "Agree that you leave early rather than defend — most deaths happen to people who left too late",
    ],
    HazardType.DROUGHT: [
        "Repair leaks and cover open water storage before the dry season deepens",
        "Plan which crops or animals you would keep if water halved, and which you would sell",
        "Note where the nearest reliable water point is and how far it is to carry from",
        "Talk to neighbours about sharing transport for water and fodder — it is cheaper shared",
    ],
    HazardType.LANDSLIDE: [
        "Look at the slope above and below your home for cracks, bulges, or trees leaning downhill",
        "Keep gutters and drains clear so rainwater leaves the slope instead of soaking into it",
        "Know which way to move sideways off a slope — not downhill, which is where the debris goes",
        "Do not dig into or build on the toe of a steep slope",
    ],
}

# What to do because something is happening now.
ELEVATED_ACTIONS: dict[HazardType, list[str]] = {
    HazardType.EARTHQUAKE: [
        "Treat any building that cracked in the recent shaking as unsafe until someone qualified inspects it",
        "Expect aftershocks and drop, cover and hold on when one starts — do not run outside mid-shake",
        "Clear heavy items from above beds and doorways tonight",
        "Keep shoes, water and a torch beside you while you sleep",
    ],
    HazardType.TSUNAMI: [
        "Move inland and uphill now if you felt strong shaking — do not wait for confirmation",
        "Go on foot if roads are crowded; walking beats a stationary car",
        "Stay at height for several hours — later waves are often larger than the first",
        "Follow your national tsunami warning centre, not social media, for the all-clear",
    ],
    HazardType.VOLCANO: [
        "Follow the evacuation zone boundaries set by your volcano observatory, including any exclusion radius",
        "Wear a fitted dust mask and goggles outdoors while ash is falling",
        "Stay out of valleys and river channels downstream — lahars travel far faster than a person can run, even in dry weather",
        "Cover water tanks and bring livestock feed under shelter before ash arrives",
    ],
    HazardType.FLOOD: [
        "Move livestock, grain and equipment to high ground today, before roads flood",
        "Put documents, cash, phone and medicine in a waterproof bag you can carry",
        "Never walk or drive through moving water — 15 cm will take your footing and 60 cm will move a vehicle",
        "Switch off electricity at the mains before water reaches sockets",
    ],
    HazardType.CYCLONE: [
        "Bring inside or tie down anything outside that wind can lift — sheeting, tools, furniture",
        "Fill containers with drinking water now, as pumps stop when the power goes",
        "Shelter in the smallest interior room away from windows once winds rise",
        "Charge phones and torches and expect the network to fail at the peak",
    ],
    HazardType.EXTREME_HEAT: [
        "Drink water through the day without waiting to feel thirsty",
        "Stay out of the sun between late morning and mid-afternoon, and stop outdoor work in those hours",
        "Check on elderly neighbours and anyone living alone at least twice a day",
        "Never leave a child or an animal in a parked vehicle, even briefly",
        "Get anyone who stops sweating, becomes confused or faints into shade and cool them immediately — that is heatstroke and it is a medical emergency",
    ],
    HazardType.WILDFIRE: [
        "Leave early if you have decided to leave — roads close and visibility drops once fire is near",
        "Do not use machinery, open flame or burn rubbish while these conditions hold",
        "Keep a bag packed with documents, medicine and water in the vehicle",
        "Wet down the ground around buildings and close windows against embers",
    ],
    HazardType.DROUGHT: [
        "Sell or move the stock you cannot water now, while prices and animals still hold value",
        "Switch to a shorter-cycle or drought-tolerant seed if planting is still ahead of you",
        "Ration and cover stored water, and prioritise drinking and cooking over irrigation",
        "Register early with any local relief or destocking programme rather than waiting for it to reach you",
    ],
    HazardType.LANDSLIDE: [
        "Move away from the base of steep slopes while heavy rain continues, especially at night",
        "Leave immediately if you hear cracking, rumbling, or see mud or water suddenly change colour",
        "Avoid roads cut into hillsides — the cut face is where failures start",
        "Do not return to a slope that has already moved; the ground stays unstable for days",
    ],
}

# Prepended at EXTREME. At this level the only question worth answering is
# whether to stay, and the answer needs to be the first thing read.
EXTREME_PREFIX: dict[HazardType, str] = {
    HazardType.FLOOD: "Leave for higher ground now if you are on the floodplain — do not wait for water to reach the door",
    HazardType.TSUNAMI: "Move inland and uphill immediately and stay there",
    HazardType.VOLCANO: "Leave the evacuation zone now if the observatory has told you to",
    HazardType.CYCLONE: "Get into a strong shelter now and stay there until the wind has fully passed",
    HazardType.WILDFIRE: "Leave now if you have any plan to leave — do not wait to see the fire",
    HazardType.LANDSLIDE: "Move off and away from the slope now, especially if you are below it",
    HazardType.EXTREME_HEAT: "Get to the coolest place available and stop all outdoor work",
    HazardType.EARTHQUAKE: "Stay out of any building that was damaged in the shaking",
    HazardType.DROUGHT: "Secure drinking water for your household and animals before anything else",
}

# One extra action tailored to what a reader's day actually contains. Roles the
# LLM handles well on its own are omitted rather than padded.
ROLE_ACTIONS: dict[tuple[HazardType, UserRole], str] = {
    (HazardType.FLOOD, UserRole.FARMER): "Harvest what is ready now, even if slightly early — a partial harvest beats a flooded field",
    (HazardType.FLOOD, UserRole.PASTORALIST): "Move herds to known high ground before crossings become impassable",
    (HazardType.FLOOD, UserRole.COUNTY_OFFICER): "Pre-position boats and fuel, and warn clinics and schools in the flood zone today",
    (HazardType.FLOOD, UserRole.TEACHER): "Decide now whether the school opens tomorrow, and tell parents before nightfall",
    (HazardType.DROUGHT, UserRole.PASTORALIST): "Plan migration routes early while water points on the way still hold",
    (HazardType.DROUGHT, UserRole.FARMER): "Hold back some seed rather than planting everything into uncertain rain",
    (HazardType.EXTREME_HEAT, UserRole.TEACHER): "Move classes to the coolest rooms and cancel outdoor activity in the afternoon",
    (HazardType.EXTREME_HEAT, UserRole.COUNTY_OFFICER): "Open a cool public space and publish where it is",
    (HazardType.WILDFIRE, UserRole.PASTORALIST): "Move herds away from unburnt fuel and toward already-grazed or bare ground",
    (HazardType.EARTHQUAKE, UserRole.TEACHER): "Run a drop-cover-hold drill with your class this week and check nothing heavy hangs over the desks",
    (HazardType.VOLCANO, UserRole.COUNTY_OFFICER): "Confirm the current exclusion radius with the observatory and check evacuation routes are open",
    (HazardType.CYCLONE, UserRole.COUNTY_OFFICER): "Open shelters before the wind arrives, not after",
    # Fishers and boat operators: their workplace is where floods, surges and
    # tsunami arrive first.
    (HazardType.FLOOD, UserRole.FISHER): "Pull boats and nets well above the highest flood line and tie them to something fixed",
    (HazardType.CYCLONE, UserRole.FISHER): "Do not go out on the water; bring boats ashore and secure them well above the storm surge line",
    (HazardType.TSUNAMI, UserRole.FISHER): "If you are already at sea in water deeper than 100 metres, stay out there; if you are ashore, leave the boat and go to high ground on foot",
    (HazardType.EXTREME_HEAT, UserRole.FISHER): "Carry extra drinking water and shade on the boat, and be back ashore before midday",
    # Outdoor and daily-wage workers: the people who cannot simply stay inside.
    (HazardType.EXTREME_HEAT, UserRole.OUTDOOR_WORKER): "Move heavy work to early morning, drink water every 15 to 20 minutes in the shade, and stop at once if you feel dizzy or confused",
    (HazardType.WILDFIRE, UserRole.OUTDOOR_WORKER): "Stop grinding, welding, cutting and any other work that throws sparks while these conditions last",
    (HazardType.CYCLONE, UserRole.OUTDOOR_WORKER): "Stop work at height and tie down loose sheets, materials and scaffolding before the wind rises",
    (HazardType.EARTHQUAKE, UserRole.OUTDOOR_WORKER): "Stay off scaffolding and out of trenches and damaged structures until someone qualified has checked them",
    (HazardType.VOLCANO, UserRole.OUTDOOR_WORKER): "Wear a fitted N95 mask for any outdoor work during ashfall, and keep off roofs loaded with ash",
    (HazardType.FLOOD, UserRole.OUTDOOR_WORKER): "Do not work in trenches, drains or basements while the water is rising",
    # Drivers: most flood deaths in many countries happen in vehicles.
    (HazardType.FLOOD, UserRole.DRIVER): "Turn back at any flooded road or bridge — 60 cm of moving water can float a car or minibus",
    (HazardType.LANDSLIDE, UserRole.DRIVER): "Avoid roads below steep cut slopes during and after heavy rain, and never stop or park beneath them",
    (HazardType.VOLCANO, UserRole.DRIVER): "Drive slowly with headlights on in ashfall, and keep out of river valleys below the volcano",
    (HazardType.CYCLONE, UserRole.DRIVER): "Finish trips and park away from trees, power lines and the shore before the wind arrives",
    (HazardType.WILDFIRE, UserRole.DRIVER): "Keep the tank at least half full and never drive into smoke you cannot see through",
    (HazardType.EARTHQUAKE, UserRole.DRIVER): "If shaking starts while you drive, stop clear of bridges, overpasses and buildings and stay in the vehicle",
    (HazardType.EXTREME_HEAT, UserRole.DRIVER): "Carry drinking water for yourself and your passengers, and rest in shade during the hottest hours",
    # Shopkeepers and traders: stock and cash are a family's whole savings.
    (HazardType.FLOOD, UserRole.TRADER): "Raise stock off the floor or move it out of the flood zone today, and take cash and records with you",
    (HazardType.CYCLONE, UserRole.TRADER): "Move stock inside, close the shutters, and take cash and records home with you",
    (HazardType.EARTHQUAKE, UserRole.TRADER): "Move heavy goods off high shelves and keep the shop's exit clear",
    (HazardType.EXTREME_HEAT, UserRole.TRADER): "Shade your stall and keep perishable food and medicine out of the sun",
    # Health workers: the people everyone else will arrive at.
    (HazardType.EXTREME_HEAT, UserRole.HEALTH_WORKER): "Get ready to cool heatstroke patients fast with cold water and fans, and check on patients who are elderly or take diuretics",
    (HazardType.FLOOD, UserRole.HEALTH_WORKER): "Stock oral rehydration salts for diarrhoea and waterborne disease, and check the clinic's own water supply",
    (HazardType.EARTHQUAKE, UserRole.HEALTH_WORKER): "Review the mass-casualty plan and which parts of the building are safe to use after shaking",
    (HazardType.CYCLONE, UserRole.HEALTH_WORKER): "Move essential medicines and records above flood level and check the generator has fuel",
    (HazardType.WILDFIRE, UserRole.HEALTH_WORKER): "Expect breathing problems from smoke and check your stocks of inhalers and oxygen",
    (HazardType.VOLCANO, UserRole.HEALTH_WORKER): "Expect breathing and eye problems from ash, and stock masks, eye wash and inhalers",
    (HazardType.DROUGHT, UserRole.HEALTH_WORKER): "Screen young children for malnutrition at every visit while the drought lasts",
    # Parents and carers: they act for people who cannot act for themselves.
    (HazardType.FLOOD, UserRole.CAREGIVER): "Pack medicine, baby supplies and documents for everyone you look after, and agree who carries whom if you must leave",
    (HazardType.EXTREME_HEAT, UserRole.CAREGIVER): "Give babies, children and elderly relatives water often, and check them every few hours for sleepiness, dry mouth or confusion",
    (HazardType.EARTHQUAKE, UserRole.CAREGIVER): "Agree who reaches each child or older relative when shaking starts, and teach children to drop, cover and hold on",
    (HazardType.TSUNAMI, UserRole.CAREGIVER): "Agree with the school where children go in a tsunami warning — never drive to the coast to collect them",
    (HazardType.CYCLONE, UserRole.CAREGIVER): "Keep a week of every medicine your family needs, and charge any medical device before the power goes",
    (HazardType.WILDFIRE, UserRole.CAREGIVER): "Keep children and anyone with asthma indoors with windows shut when smoke arrives",
    (HazardType.VOLCANO, UserRole.CAREGIVER): "Keep children and anyone with asthma indoors while ash is falling",
    (HazardType.LANDSLIDE, UserRole.CAREGIVER): "During heavy rain, have children and elderly relatives sleep on the side of the house away from the slope, or with family on safer ground",
    # Visitors: they do not know the routes, the signs or the local warnings.
    (HazardType.TSUNAMI, UserRole.TRAVELLER): "Find the tsunami evacuation route from your hotel or beach today — if the ground shakes or the sea pulls back, go uphill at once",
    (HazardType.VOLCANO, UserRole.TRAVELLER): "Check the current exclusion zone before any trek or visit, and turn back when a local guide says so",
    (HazardType.EARTHQUAKE, UserRole.TRAVELLER): "Note the exits and the nearest open space at your hotel, and keep shoes and a torch by the bed",
    (HazardType.FLOOD, UserRole.TRAVELLER): "Delay the trip or choose a route away from rivers and low bridges",
    (HazardType.CYCLONE, UserRole.TRAVELLER): "Decide now whether to leave or stay put — airports, ferries and roads close well before the storm",
    (HazardType.WILDFIRE, UserRole.TRAVELLER): "Avoid hiking and camping in forest or bush while these conditions hold, and know two ways out",
    (HazardType.EXTREME_HEAT, UserRole.TRAVELLER): "Plan sightseeing for early morning and evening, and carry water everywhere",
    (HazardType.LANDSLIDE, UserRole.TRAVELLER): "Avoid mountain roads and trekking routes during and just after heavy rain",
}


def actions_for(
    hazard: HazardType,
    risk_level: RiskLevel,
    role: UserRole,
    has_active_event: bool = True,
) -> list[str]:
    """
    The action list for a hazard at a risk level, tailored to the reader.

    `has_active_event` exists because risk level alone picks the wrong set for
    the unforecastable hazards. An earthquake card sits at MODERATE permanently
    in a seismic city — that is its readiness floor, not an event — and the
    elevated set opens with "treat any building that cracked in the recent
    shaking as unsafe", which is alarming nonsense on an ordinary Tuesday in
    Kathmandu. When nothing has actually happened, the routine set is the
    correct and more useful advice.
    """
    from app.hazards.registry import meta

    elevated = risk_level in (RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.EXTREME)
    if elevated and not meta(hazard).forecastable and not has_active_event:
        elevated = False

    base = list((ELEVATED_ACTIONS if elevated else ROUTINE_ACTIONS).get(hazard, []))

    role_action = ROLE_ACTIONS.get((hazard, role))
    if role_action:
        # Second position: after the single most urgent generic action, but
        # above the rest, since it is the one written for this reader.
        base.insert(1, role_action)

    if risk_level == RiskLevel.EXTREME and elevated and hazard in EXTREME_PREFIX:
        base.insert(0, EXTREME_PREFIX[hazard])

    return base[:6]
