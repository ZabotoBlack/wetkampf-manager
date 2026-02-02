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

    @staticmethod
    def calculate_p_stufen(startwert: float, deductions: float) -> float:
        """
        Mode A: Final = D-Note (Startwert) - Deductions
        """
        score = startwert - deductions
        return max(0.0, score)

    @staticmethod
    def calculate_lk(d_note: float, e_note: float, neutral: float) -> float:
        """
        Mode B: Final = D-Note + E-Note - Neutral
        Usually E-Note is (10 - execution_deduction), passed here as pre-calc or raw
        """
        score = d_note + e_note - neutral
        return max(0.0, score)
