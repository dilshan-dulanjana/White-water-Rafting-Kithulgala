"""Landing-page sections: one validated model per section, with its starter text as defaults.

To add a section, add a model here, then render it on the site and list it in the admin editor.
Starter text states only facts about the river and how booking works. Claims about the business
(years, ratings, certificates) are for the Admin to add.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.validators import SafeUrl


class Section(BaseModel):
    model_config = ConfigDict(extra="ignore")
    visible: bool = True
    title: str = Field(default="", max_length=120)
    subtitle: str = Field(default="", max_length=500)

    @model_validator(mode="before")
    @classmethod
    def _join_old_titles(cls, raw: Any) -> Any:
        """Sections saved by the first version split the title into coloured pieces."""
        if isinstance(raw, dict):
            old = [raw.get(k) for k in ("title_line1", "title_highlight", "title_line3")]
            if any(old) and not raw.get("title"):
                return {**raw, "title": " ".join(str(p) for p in old if p)}
            if raw.get("highlight"):
                return {**raw, "title": f"{raw.get('title', '')} {raw['highlight']}".strip()}
        return raw


class Item(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)


class HeroSection(Section):
    title: str = Field(default="Raft the Kelani River at Kithulgala", max_length=120)
    subtitle: str = Field(
        default="Guided white water trips through the rainforest. Pick a time online and pay when you arrive.",
        max_length=500,
    )
    primary_cta_label: str = Field(default="Book a trip", max_length=40)
    primary_cta_href: SafeUrl = "/book"
    secondary_cta_label: str = Field(default="See packages", max_length=40)
    secondary_cta_href: SafeUrl = "/#packages"
    background_image_url: SafeUrl = ""
    mobile_image_url: SafeUrl = ""  # a tall photo for phones

    @model_validator(mode="after")
    def _old_booking_anchor(self) -> HeroSection:
        if self.primary_cta_href == "/#booking":
            self.primary_cta_href = "/book"
        return self


class StepsSection(Section):
    title: str = Field(default="From booking to the river", max_length=120)
    steps: list[Item] = Field(
        default_factory=lambda: [
            Item(title="Choose your trip", description="Pick a package or activities, a date and a time."),
            Item(title="We confirm by phone", description="We call or WhatsApp you to confirm your place."),
            Item(
                title="Meet us in Kithulgala",
                description="Change, fit your life jacket and helmet, and hear the safety briefing.",
            ),
            Item(title="Raft, then pay", description="Pay at the center in cash or by card."),
        ],
        max_length=6,
    )


class AboutSection(Section):
    title: str = Field(default="Know before you go", max_length=120)
    image_url: SafeUrl = ""
    paragraphs: list[str] = Field(
        default_factory=lambda: [
            "Kithulgala sits on the Kelani River, in wet-zone rainforest between Colombo and the hill "
            "country. The film The Bridge on the River Kwai was shot here."
        ],
        max_length=6,
    )
    features: list[Item] = Field(
        default_factory=lambda: [
            Item(title="Guides on every raft", description="A guide steers each raft and calls the strokes."),
            Item(title="Gear included", description="Life jacket, helmet and paddle come with every trip."),
            Item(
                title="What to bring",
                description="Clothes that can get wet, shoes that stay on, a towel and a dry change.",
            ),
        ],
        max_length=8,
    )


class GallerySection(Section):
    title: str = Field(default="On the river", max_length=120)


class ActivitiesSection(Section):
    title: str = Field(default="Activities", max_length=120)
    subtitle: str = Field(default="Book one, or combine a few into a day.", max_length=500)


class PackagesSection(Section):
    title: str = Field(default="Rafting packages", max_length=120)
    subtitle: str = Field(default="Ready-made trips, priced per person.", max_length=500)


class EventsSection(Section):
    title: str = Field(default="Events and offers", max_length=120)


class ReviewsSection(Section):
    title: str = Field(default="What guests say", max_length=120)


class FaqSection(Section):
    title: str = Field(default="Questions", max_length=120)


class BlogSection(Section):
    title: str = Field(default="Stories from the river", max_length=120)


class ContactSection(Section):
    title: str = Field(default="Find us", max_length=120)
    subtitle: str = Field(default="Message us, call us, or open the map.", max_length=500)


class FooterSection(Section):
    tagline: str = Field(default="White water rafting on the Kelani River, Sri Lanka.", max_length=300)
    copyright: str = Field(default="Kithulgala Rafting. All rights reserved.", max_length=200)


SECTIONS: dict[str, type[Section]] = {
    "hero": HeroSection,
    "activities": ActivitiesSection,
    "packages": PackagesSection,
    "events": EventsSection,
    "steps": StepsSection,
    "about": AboutSection,
    "gallery": GallerySection,
    "reviews": ReviewsSection,
    "faq": FaqSection,
    "blog": BlogSection,
    "contact": ContactSection,
    "footer": FooterSection,
}


def load_section(key: str, saved: dict[str, Any] | None) -> dict[str, Any]:
    """Saved data over defaults. Invalid old data falls back to defaults instead of breaking the page."""
    model = SECTIONS[key]
    try:
        return model.model_validate(saved or {}).model_dump()
    except ValueError:
        return model().model_dump()
