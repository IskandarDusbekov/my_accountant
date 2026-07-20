import json

from django.shortcuts import render
from django.views.generic import TemplateView

from accounts.mixins import AdminRequiredMixin, ApprovedUserMixin

from . import services


def home(request):
    """Bosh sahifa: mehmonga tanishtiruv (landing), kirganga dashboard."""
    if request.user.is_authenticated:
        return DashboardView.as_view()(request)
    return render(request, 'landing.html')


class DashboardView(ApprovedUserMixin, TemplateView):
    template_name = 'dashboard/index.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx.update(services.dashboard_stats(user))
        ctx['recent'] = services.recent_transactions(user)
        ctx['monthly_json'] = json.dumps(services.monthly_series(user))
        ctx['category_json'] = json.dumps(services.expense_by_category(user))
        return ctx


class ReportsView(ApprovedUserMixin, TemplateView):
    template_name = 'dashboard/reports.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx.update(services.dashboard_stats(user))
        ctx['monthly'] = services.monthly_series(user, months=12)
        ctx['monthly_json'] = json.dumps(ctx['monthly'])
        ctx['category_json'] = json.dumps(services.expense_by_category(user))
        return ctx


class AnalyticsView(ApprovedUserMixin, TemplateView):
    template_name = 'dashboard/analytics.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx['monthly_json'] = json.dumps(services.monthly_series(user, months=12))
        ctx['category_json'] = json.dumps(services.expense_by_category(user))
        ctx.update(services.dashboard_stats(user))
        return ctx


class AdminPanelView(AdminRequiredMixin, TemplateView):
    """Administrator uchun umumiy boshqaruv paneli."""
    template_name = 'dashboard/admin_panel.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        stats = services.admin_stats()
        ctx.update(stats)
        ctx['growth_json'] = json.dumps(stats['growth'])
        return ctx
