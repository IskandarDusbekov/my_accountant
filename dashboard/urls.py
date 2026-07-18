from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.DashboardView.as_view(), name='index'),
    path('reports/', views.ReportsView.as_view(), name='reports'),
    path('analytics/', views.AnalyticsView.as_view(), name='analytics'),
    path('admin-panel/', views.AdminPanelView.as_view(), name='admin_panel'),
]
