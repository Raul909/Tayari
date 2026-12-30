"""
Who the advice is for, as told to the model.

These describe a person and never a hazard, because every hazard, the assistant and the basin
chat share them. The flood prompt adds the river itself.
"""

from app.models.schemas import UserRole

ROLE_DESCRIPTIONS = {
    UserRole.GENERAL: "a resident of the area",
    UserRole.FARMER: "a small-scale farmer who grows crops and keeps some livestock",
    UserRole.PASTORALIST: "a pastoralist herder who moves livestock between grazing land and water points",
    UserRole.FISHER: "a fisher or boat operator who works on the sea, a lake or a river and keeps a boat and gear at the shore",
    UserRole.OUTDOOR_WORKER: "a daily-wage outdoor worker (construction, farm labour, street vending or delivery) who cannot easily stop work",
    UserRole.DRIVER: "a bus, truck, taxi, motorbike-taxi or delivery driver who spends the day on the roads",
    UserRole.TRADER: "a shopkeeper or market trader with stock, a stall or a small shop to protect",
    UserRole.HEALTH_WORKER: "a nurse, doctor or community health worker at a clinic or hospital",
    UserRole.TEACHER: "a teacher or head teacher responsible for students' safety and school property",
    UserRole.STUDENT: "a student or young person",
    UserRole.CAREGIVER: "a parent or carer responsible for young children, elderly relatives or someone with a disability at home",
    UserRole.TRAVELLER: "a visitor or traveller who does not know the area, its warning signs or its evacuation routes",
    UserRole.COMMUNITY_LEADER: "a village or neighbourhood leader who informs and organises their community",
    UserRole.COUNTY_OFFICER: "a local government or disaster management officer (district, county or municipality) who coordinates emergency response",
}
