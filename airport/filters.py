import django_filters

from airport.models import Flight


class FlightFilter(django_filters.FilterSet):
    source = django_filters.CharFilter(
        field_name="route__source__closest_big_city", lookup_expr="icontains"
    )
    destination = django_filters.CharFilter(
        field_name="route__destination__closest_big_city",
        lookup_expr="icontains",
    )
    date = django_filters.DateFilter(
        field_name="departure_time", lookup_expr="date"
    )

    class Meta:
        model = Flight
        fields = ("source", "destination", "date")
