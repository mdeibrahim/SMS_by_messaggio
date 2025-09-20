from django.urls import path
from . import views

urlpatterns = [
    path('messages/', views.messages_webhook, name='messages_webhook'),
    path('general/', views.general_webhook, name='general_webhook'),
    path('sending/', views.Sent_message, name='sending_webhook'),  # new webhook endpoint
]
