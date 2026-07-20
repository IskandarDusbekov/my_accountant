from django.urls import path

from . import admin_views, views

app_name = 'dashboard'

urlpatterns = [
    path('', views.DashboardView.as_view(), name='index'),
    path('reports/', views.ReportsView.as_view(), name='reports'),
    path('analytics/', views.AnalyticsView.as_view(), name='analytics'),

    # Administrator paneli
    path('admin-panel/', views.AdminPanelView.as_view(), name='admin_panel'),
    path('admin-panel/users/', admin_views.users_list, name='admin_users'),
    path('admin-panel/users/<int:pk>/', admin_views.user_detail, name='admin_user_detail'),
    path('admin-panel/users/<int:pk>/action/', admin_views.user_action, name='admin_user_action'),
    path('admin-panel/task/', admin_views.run_task, name='admin_run_task'),
]
