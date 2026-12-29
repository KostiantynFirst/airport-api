from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    Crew,
    Flight,
    Route,
)


class Command(BaseCommand):
    help = "Create demo data"

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        warsaw, _ = Airport.objects.get_or_create(
            name="Warsaw Chopin", defaults={"closest_big_city": "Warsaw"}
        )
        barcelona, _ = Airport.objects.get_or_create(
            name="Barcelona El Prat",
            defaults={"closest_big_city": "Barcelona"},
        )
        route, _ = Route.objects.get_or_create(
            source=warsaw, destination=barcelona, defaults={"distance": 1870}
        )
        jet, _ = AirplaneType.objects.get_or_create(name="Narrow-body jet")
        airplane, _ = Airplane.objects.get_or_create(
            name="Boeing 737-800",
            defaults={"rows": 31, "seats_in_row": 6, "airplane_type": jet},
        )
        pilot, _ = Crew.objects.get_or_create(
            first_name="Olena", last_name="Demo"
        )
        departure = timezone.now() + timedelta(days=7)
        flight, created = Flight.objects.get_or_create(
            flight_number="DEMO101",
            defaults={
                "route": route,
                "airplane": airplane,
                "departure_time": departure,
                "arrival_time": departure + timedelta(hours=3),
            },
        )
        if created:
            flight.crew.add(pilot)
        self.stdout.write(self.style.SUCCESS("Demo data is ready"))
