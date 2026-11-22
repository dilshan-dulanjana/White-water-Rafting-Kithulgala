"""Default landing-page CMS sections & Pydantic validators per section key."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from pydantic import BaseModel, Field

HeroIcon = Literal["users", "clock", "shield", "waves", "star", "award"]
FeatureIcon = Literal["shield", "award", "clock", "users", "leaf", "zap", "waves", "star"]


class HeroStat(BaseModel):
    value: str = Field(max_length=32)
    label: str = Field(max_length=60)
    icon: HeroIcon = "waves"


class HeroSectionData(BaseModel):
    visible: bool = True
    badge: str = "Sri Lanka's #1 Rafting Experience"
    title_line1: str = "Ride the"
    title_highlight: str = "Wild Rapids"
    title_line3: str = "of Kithulgala"
    subtitle: str = (
        "Plunge into the thundering white waters of the Kelani River. "
        "From family-friendly floats to heart-pumping extreme rapids — "
        "your unforgettable Sri Lankan jungle adventure starts here."
    )
    primary_cta_label: str = "Book Your Ride"
    primary_cta_href: str = "/#booking"
    secondary_cta_label: str = "View Packages"
    secondary_cta_href: str = "/#packages"
    background_image_url: str = ""
    stats: list[HeroStat] = Field(default_factory=list, max_length=6)


class SectionHeaderData(BaseModel):
    visible: bool = True
    eyebrow: str = ""
    title: str = ""
    highlight: str = ""
    subtitle: str = ""


class MiniStat(BaseModel):
    value: str = Field(max_length=32)
    label: str = Field(max_length=60)


class AboutFeature(BaseModel):
    icon: FeatureIcon = "shield"
    title: str = Field(max_length=80)
    description: str = Field(max_length=300)


class AboutSectionData(SectionHeaderData):
    paragraphs: list[str] = Field(default_factory=list)
    mini_stats: list[MiniStat] = Field(default_factory=list)
    features: list[AboutFeature] = Field(default_factory=list)


class GallerySectionData(SectionHeaderData):
    instagram_url: str = "https://instagram.com"


class BookingSectionData(SectionHeaderData):
    trust_badges: list[str] = Field(default_factory=list)


class ContactSectionData(SectionHeaderData):
    intro: str = ""


class FooterSectionData(BaseModel):
    visible: bool = True
    tagline: str = (
        "Sri Lanka's premier white water rafting experience on the legendary Kelani River. "
        "Where every wave is a new adventure."
    )
    copyright: str = "Kithulgala Rafting Adventures. All rights reserved."


SECTION_MODELS: dict[str, type[BaseModel]] = {
    "hero": HeroSectionData,
    "about": AboutSectionData,
    "packages": SectionHeaderData,
    "events": SectionHeaderData,
    "gallery": GallerySectionData,
    "reviews": SectionHeaderData,
    "booking": BookingSectionData,
    "faq": SectionHeaderData,
    "blog": SectionHeaderData,
    "contact": ContactSectionData,
    "footer": FooterSectionData,
}


DEFAULT_SECTIONS: dict[str, dict[str, Any]] = {
    "hero": {
        "visible": True,
        "badge": "Sri Lanka's #1 Rafting Experience",
        "title_line1": "Ride the",
        "title_highlight": "Wild Rapids",
        "title_line3": "of Kithulgala",
        "subtitle": (
            "Plunge into the thundering white waters of the Kelani River. "
            "From family-friendly floats to heart-pumping extreme rapids — "
            "your unforgettable Sri Lankan jungle adventure starts here."
        ),
        "primary_cta_label": "Book Your Ride",
        "primary_cta_href": "/#booking",
        "secondary_cta_label": "View Packages",
        "secondary_cta_href": "/#packages",
        "background_image_url": "",
        "stats": [
            {"value": "5000+", "label": "Adventurers", "icon": "users"},
            {"value": "15+", "label": "Years Experience", "icon": "clock"},
            {"value": "100%", "label": "Safety Record", "icon": "shield"},
            {"value": "4.9★", "label": "Guest Rating", "icon": "waves"},
        ],
    },
    "about": {
        "visible": True,
        "eyebrow": "Why Kithulgala Rafting?",
        "title": "15 Years of",
        "highlight": "Wild Adventure",
        "subtitle": "",
        "paragraphs": [
            "Nestled in the heart of Sri Lanka's rainforest, Kithulgala has been the backdrop for international kayak championships and thousands of unforgettable river adventures. The Kelani River offers everything from serene morning paddles to adrenaline-spiking grade 5 rapids.",
            "Our team of local guides — born and raised by this river — bring an intimate knowledge of every bend, rock, and wave that makes Kithulgala Rafting your #1 choice in Sri Lanka.",
        ],
        "mini_stats": [
            {"value": "5,000+", "label": "Happy Rafters"},
            {"value": "15+", "label": "Years Running"},
            {"value": "0", "label": "Accidents Ever"},
        ],
        "features": [
            {"icon": "shield", "title": "Safety First", "description": "ISO-certified safety equipment, trained guides with wilderness first aid, and comprehensive pre-trip briefings."},
            {"icon": "award", "title": "Expert Guides", "description": "Internationally certified guides who have navigated the Kelani River thousands of times."},
            {"icon": "clock", "title": "Flexible Schedules", "description": "Morning, afternoon, and sunset departures every day of the year. Book online in minutes."},
            {"icon": "users", "title": "All Group Sizes", "description": "Solo travelers, couples, families, and corporate groups (up to 100+ people)."},
            {"icon": "leaf", "title": "Eco-Responsible", "description": "Zero waste policy on the river. We actively support local river conservation and reforestation."},
            {"icon": "zap", "title": "Instant Booking", "description": "Real-time availability, instant email confirmation, and WhatsApp support 24/7."},
        ],
    },
    "packages": {
        "visible": True,
        "eyebrow": "Our Adventures",
        "title": "Choose Your",
        "highlight": "Rapids",
        "subtitle": "From gentle flows to thundering white water — we have the perfect rafting package for every adventurer.",
    },
    "events": {
        "visible": True,
        "eyebrow": "Special Offers",
        "title": "Upcoming",
        "highlight": "Events",
        "subtitle": "Seasonal offers, monsoon festivals, and corporate adventure days.",
    },
    "gallery": {
        "visible": True,
        "eyebrow": "Photo Gallery",
        "title": "Captured",
        "highlight": "Moments",
        "subtitle": "Every drop tells a story. Here are some of our favorite adventures.",
        "instagram_url": "https://instagram.com",
    },
    "reviews": {
        "visible": True,
        "eyebrow": "What Adventurers Say",
        "title": "Real Stories,",
        "highlight": "Real Thrills",
        "subtitle": "",
    },
    "booking": {
        "visible": True,
        "eyebrow": "Reserve Your Spot",
        "title": "Book Your",
        "highlight": "Adventure",
        "subtitle": "Real-time availability. Instant email confirmation. No deposit required — pay on arrival.",
        "trust_badges": [
            "Secure Booking",
            "Instant Email Confirmation",
            "WhatsApp Support",
            "Free Cancellation 48h+",
        ],
    },
    "faq": {
        "visible": True,
        "eyebrow": "Got Questions?",
        "title": "Frequently Asked",
        "highlight": "Questions",
        "subtitle": "",
    },
    "blog": {
        "visible": True,
        "eyebrow": "Adventure Stories",
        "title": "From the",
        "highlight": "River",
        "subtitle": "",
    },
    "contact": {
        "visible": True,
        "eyebrow": "Get in Touch",
        "title": "We're Here to",
        "highlight": "Help",
        "subtitle": "",
        "intro": "Have questions about our packages? Need help planning your adventure? Reach out via WhatsApp for the fastest response, or send us a message below.",
    },
    "footer": {
        "visible": True,
        "tagline": "Sri Lanka's premier white water rafting experience on the legendary Kelani River. Where every wave is a new adventure.",
        "copyright": "Kithulgala Rafting Adventures. All rights reserved.",
    },
}


def validate_section_data(key: str, raw: dict[str, Any]) -> dict[str, Any]:
    model_cls = SECTION_MODELS.get(key)
    if model_cls is None:
        raise KeyError(f"Unknown section key: {key}")
    validated = model_cls.model_validate(raw)
    return validated.model_dump()


def get_default_section(key: str) -> dict[str, Any]:
    return deepcopy(DEFAULT_SECTIONS[key])
