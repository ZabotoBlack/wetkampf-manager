"""Legacy app: apparatus per gender. Scores are computed by domain.scoring, not here."""
from models import Gender

MALE_APPARATUS = {"Boden", "Pauschenpferd", "Ringe", "Sprung", "Barren", "Reck"}
FEMALE_APPARATUS = {"Sprung", "Stufenbarren", "Balken", "Boden"}

class ScoringService:
    @staticmethod
    def validate_gender_apparatus(gender: Gender, apparatus: str) -> bool:
        if gender == Gender.MALE:
            return apparatus in MALE_APPARATUS
        elif gender == Gender.FEMALE:
            return apparatus in FEMALE_APPARATUS
        return False
