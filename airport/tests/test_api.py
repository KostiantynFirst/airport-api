from datetime import timedelta
from unittest.mock import MagicMock, patch

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.test import APITestCase

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    Flight,
    Order,
    Route,
    Ticket,
)

FLIGHTS_URL = reverse("airport:flight-list")
ORDERS_URL = reverse("airport:order-list")
OPENSKY_GET = "airport.services.opensky.requests.get"


class BaseTest(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            "user", email="user@example.com", password="pass-123"
        )
        self.admin = user_model.objects.create_superuser(
            "admin", email="admin@example.com", password="pass-123"
        )
        self.warsaw = Airport.objects.create(
            name="Chopin", closest_big_city="Warsaw"
        )
        self.barcelona = Airport.objects.create(
            name="El Prat", closest_big_city="Barcelona"
        )
        self.route = Route.objects.create(
            source=self.warsaw, destination=self.barcelona, distance=1870
        )
        self.airplane = Airplane.objects.create(
            name="Boeing",
            rows=10,
            seats_in_row=6,
            airplane_type=AirplaneType.objects.create(name="Jet"),
            icao24="48af01",
        )
        self.departure = timezone.now() + timedelta(days=1)
        self.flight = self.create_flight()
        self.client.force_authenticate(self.user)

    def create_flight(self, **kwargs) -> Flight:
        data = {
            "flight_number": "LO437",
            "route": self.route,
            "airplane": self.airplane,
            "departure_time": self.departure,
            "arrival_time": self.departure + timedelta(hours=3),
        }
        return Flight.objects.create(**{**data, **kwargs})


class FlightTests(BaseTest):
    def test_anonymous_has_no_access(self) -> None:
        self.client.force_authenticate(None)
        response = self.client.get(FLIGHTS_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_cannot_create_airport(self) -> None:
        response = self.client.post(
            reverse("airport:airport-list"),
            {"name": "New", "closest_big_city": "Lviv"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_shows_available_tickets(self) -> None:
        order = Order.objects.create(user=self.user)
        Ticket.objects.create(flight=self.flight, order=order, row=1, seat=1)
        response = self.client.get(FLIGHTS_URL)
        self.assertEqual(response.data["results"][0]["tickets_available"], 59)

    def test_filter_by_city(self) -> None:
        response = self.client.get(FLIGHTS_URL, {"source": "warsaw"})
        self.assertEqual(response.data["count"], 1)
        response = self.client.get(FLIGHTS_URL, {"source": "paris"})
        self.assertEqual(response.data["count"], 0)

    def test_arrival_must_be_after_departure(self) -> None:
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            reverse("airport:flight-detail", args=[self.flight.id]),
            {"arrival_time": self.departure - timedelta(hours=1)},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_has_no_n_plus_one(self) -> None:
        with self.assertNumQueries(2):
            self.client.get(FLIGHTS_URL)
        for number in range(5):
            self.create_flight(flight_number=f"LO{number}")
        with self.assertNumQueries(2):
            self.client.get(FLIGHTS_URL)


class OrderTests(BaseTest):
    def book(
        self,
        *places: tuple[int, int],
        flight: Flight | None = None,
    ) -> Response:
        flight = flight or self.flight
        tickets = [
            {"flight": flight.id, "row": row, "seat": seat}
            for row, seat in places
        ]
        return self.client.post(
            ORDERS_URL, {"tickets": tickets}, format="json"
        )

    def test_create_order(self) -> None:
        response = self.book((1, 1), (1, 2))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.get().user, self.user)
        self.assertEqual(Ticket.objects.count(), 2)

    def test_invalid_bookings(self) -> None:
        self.book((1, 1))
        for places in ([(1, 1)], [(2, 2), (2, 2)], [(11, 1)], [(1, 7)], []):
            with self.subTest(places=places):
                response = self.book(*places)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
        self.assertEqual(Order.objects.count(), 1)

    def test_cannot_book_departed_flight(self) -> None:
        past = timezone.now() - timedelta(days=1)
        flight = self.create_flight(
            departure_time=past, arrival_time=past + timedelta(hours=3)
        )
        response = self.book((1, 1), flight=flight)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_sees_only_own_orders(self) -> None:
        Order.objects.create(user=self.admin)
        response = self.client.get(ORDERS_URL)
        self.assertEqual(response.data["count"], 0)


class LiveTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.url = reverse("airport:flight-live", args=[self.flight.id])

    @patch(OPENSKY_GET)
    def test_live_position_is_cached(self, mock_get: MagicMock) -> None:
        mock_get.return_value.json.return_value = {
            "states": [
                [
                    "48af01", "LOT437  ", "Poland", 1700000000, 1700000000,
                    20.9, 52.1, 10000.0, False, 250.0, 180.0, 0.0,
                    None, 10100.0, None, False, 0,
                ]
            ]
        }
        response = self.client.get(self.url)
        self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["callsign"], "LOT437")
        self.assertEqual(response.data["speed_kmh"], 900)
        mock_get.assert_called_once()

    @patch(OPENSKY_GET)
    def test_aircraft_not_visible(self, mock_get: MagicMock) -> None:
        mock_get.return_value.json.return_value = {"states": None}
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    @patch(OPENSKY_GET, side_effect=requests.Timeout)
    def test_opensky_unavailable(self, mock_get: MagicMock) -> None:
        response = self.client.get(self.url)
        self.assertEqual(
            response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE
        )


class DeletionTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.client.force_authenticate(self.admin)
        order = Order.objects.create(user=self.user)
        Ticket.objects.create(flight=self.flight, order=order, row=1, seat=1)

    def test_cannot_delete_objects_with_booked_tickets(self) -> None:
        objects = (
            ("airport:flight-detail", self.flight),
            ("airport:airplane-detail", self.airplane),
            ("airport:route-detail", self.route),
            ("airport:airport-detail", self.warsaw),
        )
        for url_name, instance in objects:
            with self.subTest(url_name=url_name):
                response = self.client.delete(
                    reverse(url_name, args=[instance.id])
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
            self.assertEqual(Ticket.objects.count(), 1)

    def test_cannot_delete_airplane_type_in_use(self) -> None:
        url = reverse(
            "airport:airplanetype-detail",
            args=[self.airplane.airplane_type.id],
        )
        response = self.client.delete(url)
        self.assertEqual(
            response.status_code, status.HTTP_400_BAD_REQUEST
        )

    def test_can_delete_unused_airport(self) -> None:
        airport = Airport.objects.create(
            name="Lviv Airport", closest_big_city="Lviv"
        )
        url = reverse(
            "airport:airport-detail",
            args=[airport.id]
        )
        response = self.client.delete(url)
        self.assertEqual(
            response.status_code, status.HTTP_204_NO_CONTENT
        )
        self.assertFalse(
            Airport.objects.filter(id=airport.id).exists()
        )


class AirplaneResizeTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.client.force_authenticate(self.admin)
        order = Order.objects.create(user=self.user)
        Ticket.objects.create(
            flight=self.flight, order=order, row=5, seat=4
        )
        self.url = reverse(
            "airport:airplane-detail", args=[self.airplane.id]
        )

    def test_cannot_shrink_below_booked_seats(self) -> None:
        for data in ({"rows": 4}, {"seats_in_row": 3}):
            with self.subTest(data=data):
                response = self.client.patch(self.url, data)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn(next(iter(data)), response.data)

    def test_can_shrink_to_booked_seats(self) -> None:
        response = self.client.patch(self.url, {"rows": 5, "seats_in_row": 4})
        self.assertEqual(
            response.status_code, status.HTTP_200_OK
        )

    def change_airplane(self, rows: int, seats_in_row: int) -> Response:
        airplane = Airplane.objects.create(
            name="Replacement",
            rows=rows,
            seats_in_row=seats_in_row,
            airplane_type=self.airplane.airplane_type,
        )
        return self.client.patch(
            reverse("airport:flight-detail", args=[self.flight.id]),
            {"airplane": airplane.id},
        )

    def test_cannot_switch_to_smaller_airplane(self) -> None:
        for rows, seats in ((4, 6), (10, 3)):
            with self.subTest(rows=rows, seats=seats):
                response = self.change_airplane(rows, seats)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("airplane", response.data)

    def test_can_switch_to_fitting_airplane(self) -> None:
        response = self.change_airplane(5, 4)
        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )


class AirplaneScheduleTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.client.force_authenticate(self.admin)

    def post_flight(self, start: int, end: int) -> Response:
        return self.client.post(
            FLIGHTS_URL,
            {
                "flight_number": "LO500",
                "route": self.route.id,
                "airplane": self.airplane.id,
                "crew": [],
                "departure_time": self.departure + timedelta(hours=start),
                "arrival_time": self.departure + timedelta(hours=end),
            },
        )

    def test_cannot_overlap_flights(self) -> None:
        for start, end in ((-1, 1), (1, 2), (2, 4), (-1, 4)):
            with self.subTest(start=start, end=end):
                response = self.post_flight(start, end)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST)
                self.assertIn("airplane", response.data)

    def test_can_fly_right_after_arrival(self) -> None:
        response = self.post_flight(3, 5)
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

    def test_can_update_flight_time(self) -> None:
        flight = self.create_flight(
            departure_time=self.departure + timedelta(hours=10),
            arrival_time=self.departure + timedelta(hours=13),
        )
        response = self.client.patch(
            reverse("airport:flight-detail", args=[flight.id]),
            {"arrival_time": self.departure + timedelta(hours=14)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
