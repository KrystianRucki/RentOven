from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('new/', views.OrderCreateView.as_view(), name='create'),
    path('<int:pk>/', views.OrderDetailView.as_view(), name='detail'),
    path('<int:pk>/label.pdf', views.OrderLabelView.as_view(), name='label'),
]
