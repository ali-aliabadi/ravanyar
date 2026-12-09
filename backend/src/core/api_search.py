"""Client search for approved therapists (SPEC-0004). Thin views, as in `api.py`."""

from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StrictBool

from core import mentoring, search
from core.models import MentoringTopic, MentorListing, Specialty, TherapistProfile

router = Router()


class SearchIn(Schema):
    # In the body, never the URL: a query string lands in every access log on the way.
    q: str = Field(default="", max_length=100)
    specialty: Specialty | None = None
    available_soon: StrictBool = False


class PublicProfileOut(Schema):
    """Only what the therapist published. Never status, review or credential fields."""

    id: UUID
    display_name: str
    title: str
    specialties: list[Specialty]
    bio: str
    fee_rial: int | None

    @staticmethod
    def resolve_id(profile: TherapistProfile) -> UUID:
        return profile.account_id


class PublicProfileDetail(PublicProfileOut):
    experience_years: int | None


class MentorOut(Schema):
    id: UUID
    display_name: str
    title: str
    mentor_topics: list[MentoringTopic]

    @staticmethod
    def resolve_id(row: MentorListing) -> UUID:
        return row.profile.account_id

    @staticmethod
    def resolve_display_name(row: MentorListing) -> str:
        return row.profile.display_name

    @staticmethod
    def resolve_title(row: MentorListing) -> str:
        return row.profile.title

    @staticmethod
    def resolve_mentor_topics(row: MentorListing) -> list[MentoringTopic]:
        return [MentoringTopic(topic) for topic in row.topics]


@router.get("/academic-mentors", response=list[MentorOut])
@paginate(PageNumberPagination, page_size=20)
def academic_mentors(
    request: HttpRequest, response: HttpResponse, topic: MentoringTopic | None = None
) -> QuerySet[MentorListing]:
    response["Cache-Control"] = "no-store"
    return mentoring.browse(topic)


@router.post("/therapists/search", response=list[PublicProfileOut])
@paginate(PageNumberPagination, page_size=20)
def search_therapists(
    request: HttpRequest, response: HttpResponse, payload: SearchIn
) -> QuerySet[TherapistProfile]:
    response["Cache-Control"] = "no-store"
    return search.search(payload.q, payload.specialty, available_soon=payload.available_soon)


@router.get("/therapists/{therapist_id}", response=PublicProfileDetail)
def public_profile(request: HttpRequest, therapist_id: UUID) -> PublicProfileDetail:
    return PublicProfileDetail.model_validate(search.public_profile(therapist_id))
