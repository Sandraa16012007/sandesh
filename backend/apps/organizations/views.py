"""
Views for organizations — departments list endpoint for audience form dropdowns.
"""
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import Department
from .serializers import DepartmentSerializer


class DepartmentListView(generics.ListAPIView):
    """List active departments for audience form dropdowns."""
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated]
    queryset = Department.objects.filter(is_active=True).select_related("organization", "parent").order_by("name")
    pagination_class = None  # return the full list for selectors
