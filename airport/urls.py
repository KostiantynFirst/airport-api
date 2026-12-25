from rest_framework import routers

from airport import views

app_name = "airport"

router = routers.DefaultRouter()
router.register("crew", views.CrewViewSet)
router.register("airports", views.AirportViewSet)
router.register(
    "airplane-types",
    views.AirplaneTypeViewSet
)

urlpatterns = router.urls
