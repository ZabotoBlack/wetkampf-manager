MALE_APPARATUS = {"Boden", "Pauschenpferd", "Ringe", "Sprung", "Barren", "Reck"}
FEMALE_APPARATUS = {"Sprung", "Stufenbarren", "Balken", "Boden"}


def validate_gender_apparatus(gender: str, apparatus: str) -> bool:
    if gender == "M":
        return apparatus in MALE_APPARATUS
    if gender == "F":
        return apparatus in FEMALE_APPARATUS
    return False


def calculate_p_stufen(startwert: float, deductions: float) -> float:
    """P-Stufen: Final = Startwert (D-Note) − Abzüge."""
    return max(0.0, startwert - deductions)


def calculate_lk(d_note: float, e_note: float, neutral: float) -> float:
    """Leistungsklasse: Final = D-Note + E-Note − Neutral."""
    return max(0.0, d_note + e_note - neutral)


def calculate_final(mode: str, d_note: float, e_note: float, neutral: float) -> float:
    if mode == "P_STUFEN":
        return calculate_p_stufen(d_note, neutral)
    if mode == "LK":
        return calculate_lk(d_note, e_note, neutral)
    raise ValueError(
        f"calculate_final received invalid mode {mode!r}; expected calculate_p_stufen/p_stufen or calculate_lk/LK"
    )
