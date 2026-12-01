"""Continents & Cities List (`ws_admin/includes/continents_cities.py`)."""
CONTINENTS_AND_CITIES = {
    "Africa": ["Cairo", "Casablanca", "Johannesburg", "Lagos", "Nairobi"],
    "America": ["New_York", "Chicago", "Denver", "Los_Angeles", "Toronto", "Sao_Paulo"],
    "Asia": ["Dhaka", "Tokyo", "Singapore", "Dubai", "Shanghai", "Kolkata", "Bangkok"],
    "Europe": ["London", "Paris", "Berlin", "Rome", "Madrid", "Amsterdam"],
    "Pacific": ["Auckland", "Honolulu", "Sydney"],
    "UTC": ["UTC"],
}


def get_continents_and_cities() -> dict[str, list[str]]:
    return dict(CONTINENTS_AND_CITIES)
