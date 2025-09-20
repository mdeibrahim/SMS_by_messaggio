from django.urls import path, include

urlpatterns = [
    path('webhooks/', include('webhooks.urls')),
]
