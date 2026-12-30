"""
Flood advice written by people, in English, Somali and Swahili, for when the model cannot help.

The Somali and Swahili were reviewed by people who speak them. Change a word only with one.
"""

from app.advice.languages import FALLBACK_LANGUAGE
from app.models.schemas import (
    BasinConfig, FloodRiskScore, ImpactAssessment, Language, RiskLevel, UserRole,
)

_TITLES: dict[Language, dict[RiskLevel, str]] = {
    Language.ENGLISH: {
        RiskLevel.EXTREME: "EXTREME FLOOD WARNING — {river}",
        RiskLevel.HIGH: "HIGH FLOOD RISK — {river}",
        RiskLevel.MODERATE: "FLOOD WATCH — {river}",
        RiskLevel.LOW: "Normal Conditions — {river}",
    },
    Language.SOMALI: {
        RiskLevel.EXTREME: "DIGNIIN DAAD AH OO AADKA AH — {river}",
        RiskLevel.HIGH: "KHATAR DAAD SARE — {river}",
        RiskLevel.MODERATE: "FEEJIGNAAN DAAD — {river}",
        RiskLevel.LOW: "Xaalad Caadi — {river}",
    },
    Language.SWAHILI: {
        RiskLevel.EXTREME: "ONYO KALI LA MAFURIKO — {river}",
        RiskLevel.HIGH: "HATARI KUBWA YA MAFURIKO — {river}",
        RiskLevel.MODERATE: "TAHADHARI YA MAFURIKO — {river}",
        RiskLevel.LOW: "Hali ya Kawaida — {river}",
    },
}

_BODIES: dict[Language, str] = {
    Language.ENGLISH: (
        "The {river} at {basin} has a {probability:.0f}% probability of flooding "
        "within the next {days} days. Approximately {people:,} people, "
        "{schools} schools, and {health_facilities} "
        "health facilities are in the projected {zone_km} km flood zone. "
        "Take protective action now."
    ),
    Language.SOMALI: (
        "Webiga {river} ee {basin} wuxuu leeyahay {probability:.0f}% "
        "suurtagalnimo in daad yimaado {days} maalmood gudahood. Qiyaas ahaan "
        "{people:,} qof, {schools} dugsiyo, iyo "
        "{health_facilities} xarumo caafimaad ayaa ku jira "
        "aagga daadka ee {zone_km} km. Hadda tallaabo qaad."
    ),
    Language.SWAHILI: (
        "Mto {river} katika {basin} una uwezekano wa {probability:.0f}% wa mafuriko "
        "ndani ya siku {days} zijazo. Takriban watu {people:,}, "
        "shule {schools}, na vituo {health_facilities} "
        "vya afya viko katika eneo la mafuriko la km {zone_km}. "
        "Chukua hatua sasa."
    ),
}

# A role that is not here gets the general advice.
_ACTIONS: dict[UserRole, dict[Language, list[str]]] = {
    UserRole.FARMER: {
        Language.ENGLISH: [
            "Move stored grain and seeds to high ground immediately",
            "Relocate livestock away from the {river} floodplain",
            "Harvest any crops that are ready — do not wait",
            "Stock clean drinking water for your family (3-day supply)",
            "Keep important documents in a waterproof bag",
        ],
        Language.SOMALI: [
            "Dhaqso u guur hadhuudhka iyo abuurka meel sare",
            "Xoolaha ka fogee bannaanka daadka ee {river}",
            "Soo gooso wixii beeraha ah ee diyaar ah — ha sugin",
            "Kaydi biyo nadiif ah oo qoyskiina ku filan 3 maalmood",
            "Dokumiintiyada muhiimka ah ku kaydi boorso biyo diidda ah",
        ],
        Language.SWAHILI: [
            "Hamishia nafaka na mbegu kwenye ardhi ya juu mara moja",
            "Ondoa mifugo mbali na eneo la mafuriko la {river}",
            "Vuna mazao yoyote yaliyo tayari — usisubiri",
            "Hifadhi maji safi ya kunywa kwa familia yako (siku 3)",
            "Weka nyaraka muhimu kwenye mfuko usioweza kupenyeza maji",
        ],
    },
    UserRole.PASTORALIST: {
        Language.ENGLISH: [
            "Move your herds now to known high-ground grazing away from the {river}",
            "Do not cross the {river} or flooded crossings with livestock",
            "Water and rest animals early, and keep the herd together as water rises",
            "Store fodder and veterinary supplies on raised ground",
            "Pass the warning to other herders sharing your grazing route",
        ],
        Language.SOMALI: [
            "Hadda xoolahaaga u guuri daaqsin dhul sare oo ka fog {river}",
            "Ha kula gudbin xoolaha {river} ama meelaha daadku qabtay",
            "Waraabi oo nasi xoolaha goor hore, xeradana isku hay marka biyuhu kordhayaan",
            "Kaydi cunto xoolaad iyo daawooyin xoolaad meel sarreysa",
            "U gudbi digniinta xoolo-dhaqatada kale ee daaqa kula wadaaga",
        ],
        Language.SWAHILI: [
            "Hamisha mifugo yako sasa kwenye malisho ya ardhi ya juu mbali na {river}",
            "Usivuke {river} au vivuko vilivyofurika ukiwa na mifugo",
            "Nywesha na pumzisha wanyama mapema, na weka kundi pamoja maji yanapopanda",
            "Hifadhi malisho na dawa za mifugo kwenye sehemu iliyoinuka",
            "Peleka onyo kwa wafugaji wengine mnaoshiriki njia ya malisho",
        ],
    },
    UserRole.COMMUNITY_LEADER: {
        Language.ENGLISH: [
            "Alert every household near the {river}, starting with elderly, disabled and pregnant residents",
            "Agree an assembly point on high ground and the safest route to reach it",
            "Identify who has boats, vehicles or radios and put them on standby",
            "Relay the warning through mosque/church announcements and local FM radio",
            "Keep a simple list of who has moved and who still needs help",
        ],
        Language.SOMALI: [
            "Ogeysii qoys kasta oo u dhow {river}, laga bilaabo waayeelka, naafada iyo dumarka uurka leh",
            "Ku heshiiya meel lagu kulmo oo dhul sare ah iyo jidka ugu ammaan badan ee loo maro",
            "Ogow cida haysata doonyo, gawaari ama raadiyayaal, oo diyaar u ah",
            "Ku gudbi digniinta dhawaaqa masaajidka/kaniisadda iyo raadiyaha FM-ka degaanka",
            "Hayso liis fudud oo ah cida guurtay iyo cida weli caawimaad u baahan",
        ],
        Language.SWAHILI: [
            "Arifu kila kaya iliyo karibu na {river}, ukianza na wazee, walemavu na wajawazito",
            "Kubalianeni sehemu ya kukusanyika kwenye ardhi ya juu na njia salama ya kufika",
            "Tambua wenye mashua, magari au redio na uwaweke tayari",
            "Peleka onyo kupitia matangazo ya msikiti/kanisa na redio za FM za eneo",
            "Weka orodha rahisi ya waliohama na wanaohitaji msaada",
        ],
    },
    UserRole.COUNTY_OFFICER: {
        Language.ENGLISH: [
            "Activate the county emergency operations center",
            "Pre-position evacuation boats and supplies at {basin}",
            "Alert health facilities to prepare for waterborne disease surge",
            "Coordinate with ICPAC and national disaster authority",
            "Issue public advisory through local FM radio and community leaders",
        ],
        Language.SOMALI: [
            "Hawlgeli xarunta qorshaha gurmadka degmada",
            "Diyaari doonyaha qaxootiga iyo saadkaaga {basin}",
            "Dig xarumaha caafimaadka inay u diyaargaroobaan cudurrada biyaha",
            "La wadaag ICPAC iyo hay'adda qaran ee masiibada",
            "Soo saar digniin dadweyne oo ku dhex mar raadiyaha FM-ka",
        ],
        Language.SWAHILI: [
            "Anzisha kituo cha operesheni za dharura cha kaunti",
            "Weka mashua ya uokoaji na vifaa katika {basin}",
            "Arifu vituo vya afya kujiandaa kwa magonjwa ya maji",
            "Wasiliana na ICPAC na mamlaka ya kitaifa ya maafa",
            "Toa ushauri wa umma kupitia redio za FM na viongozi wa jamii",
        ],
    },
    UserRole.TEACHER: {
        Language.ENGLISH: [
            "Dismiss students early so they can walk home safely before waters rise",
            "Move school records, books, and computers to the highest floor or shelves",
            "Keep children away from the {river} and flooded drainage ditches",
            "Communicate with parents about emergency pickup points",
            "Turn off main electricity switches before leaving the school building",
        ],
        Language.SOMALI: [
            "Ardayda xilli hore sii daa si ay ammaan ugu gaaraan guryahooda",
            "Diiwaanka iskuulka, buugaagta, iyo kombiyuutarada gee dabaqa ugu sarreeya",
            "Carruurta ka fogee {river} iyo meelaha daadku maro",
            "Waalidiinta la socodsii meelaha carruurta loogu yimaado xilliga gurmadka",
            "Dami korontada guud ee iskuulka inta aadan bixin",
        ],
        Language.SWAHILI: [
            "Waruhusu wanafunzi waende nyumbani mapema kabla ya maji kupanda",
            "Hamishia rekodi za shule, vitabu, na kompyuta kwenye ghorofa ya juu au rafu za juu",
            "Waweke watoto mbali na {river} na mitaro iliyofurika",
            "Wasiliana na wazazi kuhusu maeneo salama ya kuwachukua watoto",
            "Zima swichi kuu ya umeme kabla ya kuondoka shuleni",
        ],
    },
    UserRole.STUDENT: {
        Language.ENGLISH: [
            "Walk home in groups and do not stop to play near the floodwaters",
            "Never try to cross the {river} or flooded roads — water is stronger than it looks",
            "Tell your parents or teacher immediately if you see the water rising quickly",
            "Help carry important light items like documents when your family moves",
            "Stay on high ground and do not drink or swim in floodwater",
        ],
        Language.SOMALI: [
            "Idinkoo koox ah guryaha aada oo ha ku ciyaarina biyaha daadka agtooda",
            "Weligaa ha isku dayin inaad ka gudubto {river} — biyuhu way ka xoog badan yihiin sida ay u muuqdaan",
            "Isla markiiba u sheeg waalidkaa ama macalinkaaga haddii aad aragto biyaha oo kor u kacaya",
            "Caawi qoyskaaga inaad qaado waraaqaha muhiimka ah marka aad guuraysaan",
            "Dhul sare joog oo ha cabin hana ku dabbaalan biyaha daadka",
        ],
        Language.SWAHILI: [
            "Tembeeni kwa vikundi kwenda nyumbani na msicheze karibu na mafuriko",
            "Usijaribu kuvuka {river} — maji yana nguvu sana",
            "Mjulishe mzazi au mwalimu mara moja ukiona maji yakipanda haraka",
            "Saidia kubeba vitu vyepesi na muhimu wakati familia inahama",
            "Kaa kwenye ardhi ya juu na usinywe wala kuogelea kwenye maji ya mafuriko",
        ],
    },
    UserRole.GENERAL: {
        Language.ENGLISH: [
            "Stay away from the {river} banks — water can rise suddenly",
            "Prepare an emergency bag with food, water, medicine, and documents",
            "Know your evacuation route to the nearest high ground",
            "Listen to local FM radio for official updates",
            "Help elderly and disabled neighbors prepare to move",
        ],
        Language.SOMALI: [
            "Ka fogow xeebaha {river} — biyuhu si kedis ah bay u kor kacaan",
            "Diyaari boorso gurmad oo ay ku jiraan cunto, biyo, daawo, iyo dokumiintiyada",
            "Ogow wadada qaxootiga ee ugu dhow dhulka sare",
            "Dhageyso raadiyaha FM-ka ee degaanka wixii war cusub ah",
            "Caawi jaarka waayeelka ah iyo naafada inay u diyaargaroobaan guuritaanka",
        ],
        Language.SWAHILI: [
            "Kaa mbali na kingo za {river} — maji yanaweza kupanda ghafla",
            "Andaa mfuko wa dharura wenye chakula, maji, dawa na nyaraka",
            "Jua njia yako ya uokoaji hadi sehemu ya juu iliyo karibu",
            "Sikiliza redio za FM za eneo lako kwa taarifa rasmi",
            "Wasaidie majirani wazee na walemavu kujiandaa kuondoka",
        ],
    },
}

LANGUAGES = frozenset(_BODIES)


def flood_template(
    basin: BasinConfig, risk: FloodRiskScore, impact: ImpactAssessment,
    role: UserRole, language: Language,
) -> tuple[Language, str, str, list[str]]:
    """The language it is really in, the title, the body and the actions."""
    language = _written_language(language)
    names = {"river": basin.river, "basin": basin.name}
    title = _TITLES[language][risk.risk_level].format(**names)
    body = _BODIES[language].format(
        **names,
        probability=risk.probability * 100,
        days=risk.threshold_exceedance_days or 3,
        people=impact.estimated_population_at_risk,
        schools=impact.schools_at_risk,
        health_facilities=impact.clinics_at_risk + impact.hospitals_at_risk,
        zone_km=impact.flood_zone_km,
    )
    actions = _ACTIONS.get(role, _ACTIONS[UserRole.GENERAL])[language]
    return language, title, body, [action.format(**names) for action in actions]


def _written_language(language: Language) -> Language:
    """
    The language there is a text in: this one, its second language, or English. The advisory
    carries that name, so the apps never show or read English as if it were Bengali.
    """
    for candidate in (language, FALLBACK_LANGUAGE.get(language)):
        if candidate in LANGUAGES:
            return candidate
    return Language.ENGLISH
