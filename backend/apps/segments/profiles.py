"""Project saved segments onto a small, non-identifying audience vocabulary."""
from collections import Counter

from django.db.models import Count

from apps.audience.models import AudienceMember
from apps.masters.models import Occupation

from .services import apply_segment_rules

OCCUPATION_GROUPS = {
    "Student": "students",
    "Teacher / Educator": "educators",
    "Healthcare Worker": "healthcare_workers",
    "Farmer": "farmers",
    "Government Employee": "employees",
    "Private Sector Employee": "employees",
}
MIN_AGGREGATE_GROUP = 10


def build_audience_profile(segment):
    rules = segment.rules or {}
    filters = rules.get("filters") or {}
    occupation_ids = set(filters.get("occupation_ids") or [])
    if occupation_ids:
        occupations = Occupation.objects.in_bulk(occupation_ids)
        if len(occupations) == len(occupation_ids):
            groups = {OCCUPATION_GROUPS.get(occupation.name) for occupation in occupations.values()}
            if len(groups) == 1 and None not in groups:
                return {"group": groups.pop(), "basis": "segment_filter"}
    age_min = filters.get("age_min")
    age_max = filters.get("age_max")
    if age_min is not None and age_min >= 60:
        return {"group": "older_adults", "basis": "segment_filter"}
    if age_max is not None and age_max <= 24:
        return {"group": "young_people", "basis": "segment_filter"}

    # Query aggregate eligible counts only. Unclassified members still count toward the total.
    counts = Counter()
    total = 0
    eligible = apply_segment_rules(AudienceMember.objects.all(), rules)
    for row in eligible.order_by().values("occupation__name").annotate(count=Count("pk")):
        total += row["count"]
        if group := OCCUPATION_GROUPS.get(row["occupation__name"]):
            counts[group] += row["count"]
    for group, count in counts.most_common(1):
        if count >= MIN_AGGREGATE_GROUP and count * 5 >= total * 4:
            return {"group": group, "basis": "aggregate"}
    return {"group": "general", "basis": "general"}
