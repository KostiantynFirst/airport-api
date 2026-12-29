from django.db.models import (
    Count,
    F,
    ProtectedError,
    QuerySet, Model,
)
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from airport.filters import FlightFilter
from airport.models import (
    AirplaneType,
    Airport,
    Crew,
    Airplane,
    Route,
    Flight,
    Order
)
from airport.serializers import (
    AirplaneTypeSerializer,
    AirportSerializer,
    CrewSerializer,
    AirplaneReadSerializer,
    AirplaneSerializer,
    RouteReadSerializer,
    RouteSerializer,
    FlightSerializer,
    FlightListSerializer,
    FlightDetailSerializer,
    OrderSerializer,
    OrderReadSerializer,
    LivePositionSerializer,
)
from airport.services.opensky import OpenSkyError, get_live_position


class ProtectedDestroyMixin:
    def perform_destroy(self, instance: Model) -> None:
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError({
                "detail": "This object is used by other records."
            })


class CrewViewSet(viewsets.ModelViewSet):
    queryset = Crew.objects.all()
    serializer_class = CrewSerializer


class AirportViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Airport.objects.all()
    serializer_class = AirportSerializer


class AirplaneTypeViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = AirplaneType.objects.all()
    serializer_class = AirplaneTypeSerializer


class AirplaneViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Airplane.objects.select_related("airplane_type")

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action in ("list", "retrieve"):
            return AirplaneReadSerializer
        return AirplaneSerializer


class RouteViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Route.objects.select_related("source", "destination")

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action in ("list", "retrieve"):
            return RouteReadSerializer
        return RouteSerializer


class FlightViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Flight.objects.all()
    filterset_class = FlightFilter

    def get_queryset(self) -> QuerySet:
        queryset = super().get_queryset().select_related(
            "route__source",
            "route__destination",
            "airplane__airplane_type",
        )
        if self.action == "list":
            queryset = queryset.annotate(
                tickets_available=(
                        F("airplane__rows") * F("airplane__seats_in_row")
                        - Count("tickets")
                )
            ).order_by("departure_time")
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("crew", "tickets")
        return queryset

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action == "list":
            return FlightListSerializer
        if self.action == "retrieve":
            return FlightDetailSerializer
        if self.action == "live":
            return LivePositionSerializer
        return FlightSerializer

    @extend_schema(responses=LivePositionSerializer, filters=False)
    @action(detail=True, methods=["get"])
    def live(
            self,
            request: Request,
            pk: str | None = None) -> Response:
        """Current position of the aircraft from OpenSky Network."""
        icao24 = self.get_object().airplane.icao24
        if not icao24:
            return Response(
                {"detail": "This airplane has no icao24 code."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            position = get_live_position(icao24)
        except OpenSkyError:
            return Response(
                {"detail": "Live tracking is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if position is None:
            return Response(
                {"detail": "The aircraft is not visible right now."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(self.get_serializer(position).data)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Order.objects.prefetch_related("tickets__flight")
    permission_classes = (IsAuthenticated,)

    def get_queryset(self) -> QuerySet:
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        return super().get_queryset().filter(user=self.request.user)

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action == "create":
            return OrderSerializer
        return OrderReadSerializer

    def perform_create(
            self,
            serializer: BaseSerializer
    ) -> None:
        serializer.save(user=self.request.user)
