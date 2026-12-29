# Airport API

REST API for searching flights, booking seats and tracking aircraft in real time.
Built with Django REST Framework. Live positions come from [OpenSky Network](https://opensky-network.org/).

## Features

- JWT authentication and user registration
- Admin panel at `/admin/`
- Swagger documentation at `/api/docs/`
- Managing airports, routes, airplanes, crew and flights (administrators only)
- Flight search by departure city, destination city and date
- Number of available seats for every flight and a list of taken seats
- Booking several tickets in one order, with protection against double booking
- Users see only their own orders
- Live position of the aircraft with caching and error handling
- Request throttling and pagination

## Tech stack

Python, Django, Django REST Framework, PostgreSQL, Docker, Simple JWT, drf-spectacular

## Run with Docker

Docker should be installed and running.

```shell
git clone https://github.com/KostiantynFirst/airport-api.git
cd airport-api
git checkout develop
cp .env.sample .env
```

Open `.env` and set your own `SECRET_KEY` and `POSTGRES_PASSWORD`, then start the project:

```shell
docker compose up --build
```

In a second terminal, load demo data and create an administrator:

```shell
docker compose exec app python manage.py seed_demo
docker compose exec app python manage.py createsuperuser
```

The API is available at http://127.0.0.1:8000/api/docs/

## Run locally

Python 3.13 is recommended. Without Docker the project uses SQLite, so no database setup is needed.

```shell
git clone https://github.com/KostiantynFirst/airport-api.git
cd airport-api
git checkout develop
python -m venv venv
```

Activate the virtual environment:

```shell
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux and macOS
```

Install dependencies and start the server:

```shell
pip install -r requirements.txt
cp .env.sample .env
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

### Environment variables

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `True` for development |
| `ALLOWED_HOSTS` | Comma-separated list of hosts |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database settings for Docker |
| `OPENSKY_CLIENT_ID`, `OPENSKY_CLIENT_SECRET` | Optional, they raise the OpenSky request limit |

## Getting access

1. Register: `POST /api/user/register/`

   ```json
   {
     "username": "passenger",
     "email": "passenger@example.com",
     "password": "Fly-high-2026"
   }
   ```

2. Get a token: `POST /api/user/token/` with `username` and `password`.
3. Send the `access` token with every request:

   ```text
   Authorization: Bearer <access token>
   ```

The access token is valid for 30 minutes. Get a new one at `POST /api/user/token/refresh/`.

To open the API pages in a browser, log in at `/admin/` with an administrator account first.

| Role | Permissions |
| --- | --- |
| Guest | Registration, token and documentation |
| User | Reading data, creating and viewing own orders |
| Administrator | Full access to airports, routes, airplanes, crew and flights |

## Main endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/airport/flights/` | Flights with available seats |
| `GET` | `/api/airport/flights/?source=warsaw&destination=barcelona&date=2027-01-03` | Flight search |
| `GET` | `/api/airport/flights/{id}/` | Flight details and taken seats |
| `GET` | `/api/airport/flights/{id}/live/` | Live aircraft position |
| `GET`, `POST` | `/api/airport/orders/` | Own orders and booking |
| `GET`, `PATCH` | `/api/user/me/` | Own profile |

Booking example, `POST /api/airport/orders/`:

```json
{
  "tickets": [
    {"row": 1, "seat": 1, "flight": 1},
    {"row": 1, "seat": 2, "flight": 1}
  ]
}
```

## Live flight tracking

Every aircraft broadcasts a unique `icao24` code. The API uses it to request the current position from OpenSky Network.

1. Open the [list of aircraft currently flying over Poland](https://opensky-network.org/api/states/all?lamin=49&lomin=18&lamax=53&lomax=23) and copy the first value of any record.
2. In the admin panel, paste it into the `Icao24` field of the airplane used in the flight.
3. Request `GET /api/airport/flights/{id}/live/`.

| Response | Meaning |
| --- | --- |
| `200` | Current coordinates, altitude and speed |
| `404` | The aircraft is not visible now or has no `icao24` code |
| `503` | OpenSky is unavailable |

Positions are cached for 2 minutes to save the OpenSky request limit.

![Live position](docs/flight-live.png)

## Tests

```shell
docker compose exec app python manage.py test
```

Without Docker, run `python manage.py test`. Requests to OpenSky are mocked, so the tests do not need an internet connection.

## Database structure

Fields added or changed compared to the original task schema are highlighted in yellow.

![Database structure](docs/db-structure.png)

## Screenshots

### Flight list

![Flight list](docs/flights-list.png)

### Flight details

![Flight details](docs/flight-detail.png)

### Orders

![Orders](docs/orders.png)

### Swagger

![Swagger](docs/swagger.png)
