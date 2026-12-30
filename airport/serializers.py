from django.db import transaction, IntegrityError
from django.db.models import Max
from django.utils import timezone
from rest_framework import serializers

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    Crew,
    Route, Flight, Ticket, Order
)


class CrewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Crew
        fields = ("id", "first_name", "last_name")


class AirportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Airport
        fields = ("id", "name", "closest_big_city")


class AirplaneTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirplaneType
        fields = ("id", "name")


class AirplaneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Airplane
        fields = (
            "id",
            "name",
            "rows",
            "seats_in_row",
            "capacity",
            "airplane_type",
            "icao24",
        )

    def validate(self, attrs: dict) -> dict:
        if self.instance is None:
            return attrs

        booked = Ticket.objects.filter(
            flight__airplane=self.instance
        ).aggregate(
            max_row=Max("row"),
            max_seat=Max("seat"))

        rows = attrs.get("rows") or self.instance.rows
        seats = attrs.get("seats_in_row") or self.instance.seats_in_row

        errors = {}
        if rows < (booked["max_row"] or 0):
            errors["rows"] = (
                f"Tickets are sold up to row {booked['max_row']}."
            )
        if seats < (booked["max_seat"] or 0):
            errors["seats_in_row"] = (
                f"Tickets are sold up to seat {booked['max_seat']}."
            )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class AirplaneReadSerializer(AirplaneSerializer):
    airplane_type = serializers.StringRelatedField()


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")

    def validate(self, attrs: dict) -> dict:
        source = attrs.get("source") or self.instance.source
        destination = attrs.get("destination") or self.instance.destination
        if source == destination:
            raise serializers.ValidationError(
                "Source and destination must be different."
            )
        return attrs


class RouteReadSerializer(RouteSerializer):
    source = AirportSerializer()
    destination = AirportSerializer()


class FlightSerializer(serializers.ModelSerializer):
    class Meta:
        model = Flight
        fields = (
            "id",
            "flight_number",
            "route",
            "crew",
            "airplane",
            "arrival_time",
            "departure_time"
        )

    def validate(self, attrs: dict) -> dict:
        departure = attrs.get("departure_time") or self.instance.departure_time
        arrival = attrs.get("arrival_time") or self.instance.arrival_time
        if arrival <= departure:
            raise serializers.ValidationError(
                {"arrival_time": "Arrival must be after departure."}
            )
        airplane = attrs.get("airplane") or self.instance.airplane
        overlapping = Flight.objects.filter(
            airplane=airplane,
            departure_time__lt=arrival,
            arrival_time__gt=departure,
        )
        if self.instance:
            overlapping = overlapping.exclude(id=self.instance.id)
        if overlapping.exists():
            raise serializers.ValidationError(
                {"airplane": "This airplane has another flight at this time."}
            )

        if self.instance:
            booked = self.instance.tickets.aggregate(
                max_row=Max("row"),
                max_seat=Max("seat"),
            )
            if (
                airplane.rows < (booked["max_row"] or 0)
                or airplane.seats_in_row < (booked["max_seat"] or 0)
            ):
                raise serializers.ValidationError(
                    {"airplane": "Booked seats do not fit this airplane."}
                )
        return attrs


class FlightListSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="route.source.name")
    destination = serializers.CharField(source="route.destination.name")
    airplane = serializers.CharField(source="airplane.name")
    tickets_available = serializers.IntegerField()

    class Meta:
        model = Flight
        fields = (
            "id",
            "flight_number",
            "departure_time",
            "arrival_time",
            "source",
            "destination",
            "airplane",
            "tickets_available",
        )


class TakenPlaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("row", "seat")


class FlightDetailSerializer(serializers.ModelSerializer):
    route = RouteReadSerializer()
    airplane = AirplaneReadSerializer()
    crew = CrewSerializer(many=True)
    taken_places = TakenPlaceSerializer(
        source="tickets",
        many=True
    )

    class Meta:
        model = Flight
        fields = (
            "id",
            "flight_number",
            "route",
            "airplane",
            "crew",
            "departure_time",
            "arrival_time",
            "taken_places",
        )


class LivePositionSerializer(serializers.Serializer):
    icao24 = serializers.CharField()
    callsign = serializers.CharField(allow_blank=True)
    latitude = serializers.FloatField(allow_null=True)
    longitude = serializers.FloatField(allow_null=True)
    altitude_m = serializers.FloatField(allow_null=True)
    speed_kmh = serializers.IntegerField(allow_null=True)
    on_ground = serializers.BooleanField()
    last_contact = serializers.DateTimeField()


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "row", "seat", "flight")

    def validate(self, attrs: dict) -> dict:
        flight = attrs["flight"]
        if flight.departure_time <= timezone.now():
            raise serializers.ValidationError(
                {"flight": "This flight has already departed."}
            )
        Ticket.validate_place(
            attrs["row"],
            attrs["seat"],
            flight.airplane,
            serializers.ValidationError,
        )
        return attrs


class OrderSerializer(serializers.ModelSerializer):
    tickets = TicketSerializer(many=True, allow_empty=False)

    class Meta:
        model = Order
        fields = ("id", "created_at", "tickets")

    def validate_tickets(
            self,
            tickets: list
    ) -> list:
        places = {(t["flight"].id, t["row"], t["seat"]) for t in tickets}
        if len(places) != len(tickets):
            raise serializers.ValidationError(
                "The same seat is listed more than once."
            )
        return tickets

    def create(self, validated_data: dict) -> Order:
        tickets = validated_data.pop("tickets")
        try:
            with transaction.atomic():
                order = Order.objects.create(**validated_data)
                for ticket in tickets:
                    Ticket.objects.create(order=order, **ticket)
        except IntegrityError:
            raise serializers.ValidationError(
                {"tickets": "One of these seats has been taken."}
            )
        return order


class TicketReadSerializer(TicketSerializer):
    flight = serializers.StringRelatedField()


class OrderReadSerializer(serializers.ModelSerializer):
    tickets = TicketReadSerializer(many=True)

    class Meta:
        model = Order
        fields = ("id", "created_at", "tickets")
