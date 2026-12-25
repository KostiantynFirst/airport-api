from django.contrib import admin

from airport.models import (
    Ticket,
    Order,
    Airplane,
    AirplaneType,
    Airport,
    Flight,
    Route,
    Crew
)


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 1


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = (TicketInline,)


admin.site.register(
    [Airplane, AirplaneType, Airport, Crew, Flight, Route, Ticket]
)
