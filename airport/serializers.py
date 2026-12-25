from rest_framework import serializers

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    Crew,
    Route, Flight, Ticket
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


class AirplaneReadSerializer(AirplaneSerializer):
    airplane_type = serializers.StringRelatedField()


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")

    def validate(self, attrs):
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

    def validate(self, attrs):
        departure = attrs.get("departure_time") or self.instance.departure_time
        arrival = attrs.get("arrival_time") or self.instance.arrival_time
        if arrival <= departure:
            raise serializers.ValidationError(
                {"arrival_time": "Arrival must be after departure."}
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
