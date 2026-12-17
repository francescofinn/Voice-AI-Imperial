"""Answer a location question using only the pilot's reviewed citation rows."""
import re
from typing import Literal
from urllib.parse import urldefrag
from uuid import UUID

from pydantic import BaseModel, Field

from .answer_models import AcademicScope, AnswerRequest


class Location(BaseModel):
    topic: str
    programme: str
    entry_cohort: str
    source_id: UUID
    version_id: UUID
    chunk_id: UUID
    title: str
    academic_year: str
    section: str
    page_label: str
    viewer_page: int = Field(ge=1)
    canonical_url: str
    content_sha256: str


class Citation(Location):
    topic: str | None = None
    programme: str | None = None
    entry_cohort: str | None = None
    academic_year: str | None = None
    section: str | None = None
    url: str


class Claim(BaseModel):
    text: str
    chunk_ids: list[UUID]


class PolicyAnswer(BaseModel):
    turn_id: UUID
    status: Literal["answered", "clarify", "unsupported"]
    text: str
    citations: list[Citation] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    release_id: UUID | None = None


PILOT = ("This prototype can locate the Resits and Progression sections for "
         "BEng Computing students who entered in 2026/27.")
DEGREE = r"(?:beng (?:in )?computing(?: \(g400\))?|computing beng|g400)"
PROGRAMME = rf"(?:{DEGREE}|computing)(?: students?| programme(?: specification)?| specification)?"
ENTRY = (r"(?:2026/27 (?:entry(?: cohort)?|cohort|entrants?)|"
         r"(?:(?:students? )?who (?:entered|started|joined)|(?:students? )?(?:entering|starting)) "
         r"(?:in )?2026/27)")

# The complete question must match. A second topic, an eligibility condition or an
# unrecognised programme left anywhere in the sentence prevents a partial answer.
NAVIGATION = re.compile(
    r"(?:please )?(?:where (?:is|are)|where (?:can|do|should) (?:i|we) "
    r"(?:find|read|look up)|(?:what|which) (?:pdf )?page (?:covers|lists|has|contains|is|are)|"
    r"(?:can you |could you )?(?:point me to|show me|link me to)) "
    r"(?:(?:the|my|our) )?(?:(?:rules?|requirements?|section|information) "
    r"(?:on|for|about) )?(?P<topic>re-?sits?|progression)"
    r"(?: (?:rules?|requirements?|section|policy|guidance|information))?"
    r"(?: (?:on|located|listed|covered))?(?: (?:for|in) (?P<context>.+))?"
)


def _normalise(value: str) -> str:
    value = " ".join(value.lower().split())
    return re.sub(r"\b2026\s*[-–—/]\s*(?:20)?27\b", "2026/27", value)


def _context(value: str) -> tuple[bool, bool] | None:
    """Recognise explicit programme and entry cohort, independently of the study year."""
    value = value.removeprefix("the ")
    if value in ("", "me", "us", "my course", "my programme", "my cohort", "my programme specification"):
        return False, False
    contexts_with_entry = (
        rf"{PROGRAMME},? (?:for |from |in )?(?:the )?{ENTRY}",
        rf"{ENTRY}(?: (?:in|on|of|to|for) {PROGRAMME})?",
        rf"2026/27 {PROGRAMME} (?:entry(?: cohort)?|cohort|entrants?)",
    )
    has_entry = any(re.fullmatch(pattern, value) for pattern in contexts_with_entry)
    if not has_entry and not re.fullmatch(rf"(?:{PROGRAMME}(?: in 2026/27)?|2026/27)", value):
        return None
    return bool(re.search(rf"\b{DEGREE}\b", value)), has_entry


def _structured_scope(scope: AcademicScope) -> tuple[bool, bool] | None:
    programme = _normalise(scope.programme or "")
    if programme and programme != "computing" and not re.fullmatch(DEGREE, programme):
        return None
    for year in (scope.entry_cohort, scope.academic_year):
        if year and _normalise(year) != "2026/27":
            return None
    if scope.study_level and _normalise(scope.study_level) not in ("undergraduate", "ug"):
        return None
    return bool(re.fullmatch(DEGREE, programme)), bool(scope.entry_cohort)


def answer_question(turn: AnswerRequest, locations: list[Location]) -> PolicyAnswer:
    unsupported = PolicyAnswer(turn_id=turn.turn_id, status="unsupported", text=PILOT)
    question = _normalise(turn.question).rstrip("?.").strip()
    # Also accept introductory context such as "For the 2026/27 cohort, where ...?"
    prefix, separator, rest = question.partition(", ")
    contexts = []
    if separator and prefix.startswith("for "):
        contexts.append(prefix.removeprefix("for "))
        question = rest
    navigation = NAVIGATION.fullmatch(question)
    scope = _structured_scope(turn.scope or AcademicScope())
    if not navigation or scope is None:
        return unsupported
    has_programme, has_cohort = scope
    contexts.append(navigation["context"] or "")
    for context in contexts:
        parsed = _context(context)
        if parsed is None:
            return unsupported
        has_programme |= parsed[0]
        has_cohort |= parsed[1]
    if not has_programme or not has_cohort:
        if not has_programme and not has_cohort:
            prompt = "Which degree programme are you on, and in which academic year did you enter it?"
        elif not has_programme:
            prompt = "Which degree programme are you on?"
        else:
            prompt = "In which academic year did you enter your programme?"
        return PolicyAnswer(turn_id=turn.turn_id, status="clarify", text=f"{prompt} {PILOT}")

    topic = "progression" if navigation["topic"] == "progression" else "resits"
    matches = [row for row in locations if row.topic == topic and row.programme == "BEng Computing"
               and row.entry_cohort == "2026/27" and row.academic_year == "2026/27"]
    if len(matches) != 1:
        unsupported.text = f"A unique verified location is unavailable for this question. {PILOT}"
        return unsupported
    row = matches[0]
    url = f"{urldefrag(row.canonical_url).url}#page={row.viewer_page}"
    citation = Citation(**row.model_dump(), url=url)
    text = f"See “{row.section}” on printed page {row.page_label} of {row.title} ({row.academic_year})."
    return PolicyAnswer(turn_id=turn.turn_id, status="answered", text=text, citations=[citation],
                        claims=[Claim(text=text, chunk_ids=[row.chunk_id])])
