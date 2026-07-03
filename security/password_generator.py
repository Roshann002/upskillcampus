"""
Cryptographically secure password generator using Python's secrets module.
"""

import secrets
import string
from dataclasses import dataclass


@dataclass
class GeneratorOptions:
    length: int = 16
    uppercase: bool = True
    lowercase: bool = True
    digits: bool = True
    special: bool = True


class PasswordGenerator:
    """Generates cryptographically secure passwords via the secrets module."""

    SPECIAL_CHARS = "!@#$%^&*()_+-=[]{}|;:,.<>?"

    def generate(self, options: GeneratorOptions) -> str:
        """
        Generate a password according to the given options.
        Guarantees at least one character from each enabled character class.
        """
        alphabet = self._build_alphabet(options)
        if not alphabet:
            raise ValueError("At least one character type must be selected.")

        # Ensure minimum one character from each required class
        required: list[str] = []
        if options.uppercase:
            required.append(secrets.choice(string.ascii_uppercase))
        if options.lowercase:
            required.append(secrets.choice(string.ascii_lowercase))
        if options.digits:
            required.append(secrets.choice(string.digits))
        if options.special:
            required.append(secrets.choice(self.SPECIAL_CHARS))

        # Fill the rest randomly
        remaining_length = max(options.length - len(required), 0)
        rest = [secrets.choice(alphabet) for _ in range(remaining_length)]

        # Shuffle so required characters don't cluster at the start
        combined = required + rest
        # Fisher-Yates shuffle via secrets.SystemRandom
        rng = secrets.SystemRandom()
        rng.shuffle(combined)
        return "".join(combined[: options.length])

    def _build_alphabet(self, options: GeneratorOptions) -> str:
        chars = ""
        if options.uppercase:
            chars += string.ascii_uppercase
        if options.lowercase:
            chars += string.ascii_lowercase
        if options.digits:
            chars += string.digits
        if options.special:
            chars += self.SPECIAL_CHARS
        return chars

    # ------------------------------------------------------------------
    # Password Strength Checker
    # ------------------------------------------------------------------

    def check_strength(self, password: str) -> dict:
        """
        Evaluate password strength.
        Returns a dict with score (0-100), label, and a list of suggestions.
        """
        score = 0
        suggestions = []

        length = len(password)
        has_upper = any(c.isupper() for c in password)
        has_lower = any(c.islower() for c in password)
        has_digit = any(c.isdigit() for c in password)
        has_special = any(c in self.SPECIAL_CHARS for c in password)

        # --- Length scoring ---
        if length >= 20:
            score += 30
        elif length >= 16:
            score += 25
        elif length >= 12:
            score += 20
        elif length >= 8:
            score += 10
        else:
            suggestions.append("Use at least 12 characters.")

        # --- Character variety ---
        if has_upper:
            score += 20
        else:
            suggestions.append("Add uppercase letters (A-Z).")

        if has_lower:
            score += 15
        else:
            suggestions.append("Add lowercase letters (a-z).")

        if has_digit:
            score += 20
        else:
            suggestions.append("Add numbers (0-9).")

        if has_special:
            score += 25
        else:
            suggestions.append("Add special characters (!@#$…).")

        # Clamp
        score = min(score, 100)

        if score >= 80:
            label, color = "Very Strong", "#00C851"
        elif score >= 60:
            label, color = "Strong", "#33b5e5"
        elif score >= 40:
            label, color = "Moderate", "#ffbb33"
        else:
            label, color = "Weak", "#ff4444"

        return {
            "score": score,
            "label": label,
            "color": color,
            "suggestions": suggestions,
            "has_upper": has_upper,
            "has_lower": has_lower,
            "has_digit": has_digit,
            "has_special": has_special,
            "length": length,
        }
