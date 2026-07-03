"""Input validation utilities."""

import re


def validate_website(website: str) -> tuple[bool, str]:
    if not website or not website.strip():
        return False, "Website/Application name cannot be empty."
    if len(website.strip()) < 2:
        return False, "Website/Application name must be at least 2 characters."
    if len(website.strip()) > 255:
        return False, "Website/Application name must be under 255 characters."
    return True, ""


def validate_username(username: str) -> tuple[bool, str]:
    if not username or not username.strip():
        return False, "Username/Email cannot be empty."
    if len(username.strip()) > 255:
        return False, "Username/Email must be under 255 characters."
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    if not password:
        return False, "Password cannot be empty."
    if len(password) < 1:
        return False, "Password cannot be empty."
    return True, ""


def validate_master_password(password: str) -> tuple[bool, str]:
    if not password:
        return False, "Master password cannot be empty."
    if len(password) < 8:
        return False, "Master password must be at least 8 characters."
    return True, ""


def validate_notes(notes: str) -> tuple[bool, str]:
    if len(notes) > 2000:
        return False, "Notes must be under 2000 characters."
    return True, ""
