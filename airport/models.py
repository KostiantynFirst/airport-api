from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q, F


class Crew(models.Model):
    first_name = models.CharField(max_length=52)
    last_name = models.CharField(max_length=52)

    class Meta:
        ordering = ("last_name", "first_name")

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}"


class Airport(models.Model):
    name = models.CharField(max_length=255, unique=True)
    closest_big_city = models.CharField(max_length=100)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Route(models.Model):
    source = models.ForeignKey(
        Airport,
        on_delete=models.PROTECT,
        related_name="departure_routes",
    )
    destination = models.ForeignKey(
        Airport,
        on_delete=models.PROTECT,
        related_name="arrival_routes",
    )
    distance = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Distance in km",
    )

    class Meta:
        ordering = ("id",)
        constraints = [
            models.UniqueConstraint(
                fields=("source", "destination"),
                name="unique_route",
            ),
            models.CheckConstraint(
                condition=~Q(source=F("destination")),
                name="route_airports_differ",
            )
        ]

    def __str__(self) -> str:
        return f"{self.source.name} - {self.destination.name}"


class AirplaneType(models.Model):
    name = models.CharField(
        max_length=255,
        unique=True
    )

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Airplane(models.Model):
    name = models.CharField(max_length=255)
    rows = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    seats_in_row = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    airplane_type = models.ForeignKey(
        AirplaneType,
        on_delete=models.PROTECT,
        related_name="airplanes",
    )
    icao24 = models.CharField(
        max_length=6,
        blank=True,
        validators=[
            RegexValidator(
                r"^[0-9a-f]{6}$",
                "Use 6 lowercase hex characters.",
            )
        ],
    )

    class Meta:
        ordering = ("name",)

    @property
    def capacity(self) -> int:
        return self.rows * self.seats_in_row

    def __str__(self) -> str:
        return self.name


class Flight(models.Model):
    flight_number = models.CharField(max_length=10)
    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name="flights",
    )
    airplane = models.ForeignKey(
        Airplane,
        on_delete=models.PROTECT,
        related_name="flights",
    )
    crew = models.ManyToManyField(
        Crew,
        related_name="flights",
        blank=True,
    )
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()

    class Meta:
        ordering = ("departure_time",)
        constraints = [
            models.CheckConstraint(
                condition=Q(arrival_time__gt=F("departure_time")),
                name="arrival_after_departure",
            )
        ]

    def __str__(self) -> str:
        return f"{self.flight_number} ({self.departure_time:%Y-%m-%d %H:%M})"


class Order(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
    )

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Order {self.id}"


class Ticket(models.Model):
    row = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    seat = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    flight = models.ForeignKey(
        Flight,
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="tickets",
    )

    class Meta:
        ordering = ("row", "seat")

        constraints = [
            models.UniqueConstraint(
                fields=("flight", "row", "seat"),
                name="unique_ticket_seat",
            )
        ]

    @staticmethod
    def validate_place(
            row: int,
            seat: int,
            airplane: Airplane,
            error_class: type[Exception]
    ) -> None:
        errors = {}
        if not 1 <= row <= airplane.rows:
            errors["row"] = f"Row must be from 1 to {airplane.rows}."
        if not 1 <= seat <= airplane.seats_in_row:
            errors["seat"] = f"Seat must be from 1 to {airplane.seats_in_row}."
        if errors:
            raise error_class(errors)

    def clean(self) -> None:
        if self.flight_id and self.row is not None and self.seat is not None:
            self.validate_place(
                self.row, self.seat, self.flight.airplane, ValidationError
            )

    def __str__(self) -> str:
        return f"{self.flight}: row {self.row}, seat {self.seat}"
