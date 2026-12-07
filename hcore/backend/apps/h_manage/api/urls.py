from django.urls import path

from apps.h_manage.api import views

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="manage-dashboard"),
    path("donors/", views.DonorListView.as_view(), name="donors"),
    path("donors/<uuid:donor_id>/", views.DonorDetailView.as_view(), name="donor"),
    path("projects/", views.ProjectListView.as_view(), name="projects"),
    path("projects/<uuid:project_id>/", views.ProjectDetailView.as_view(), name="project"),
    path("projects/<uuid:project_id>/activities/", views.ActivityListView.as_view(), name="activities"),
    path("activities/<uuid:activity_id>/", views.ActivityDetailView.as_view(), name="activity"),
    path("activities/<uuid:activity_id>/services/", views.ServiceView.as_view(), name="services"),
    path("beneficiaries/", views.BeneficiaryListView.as_view(), name="beneficiaries"),
    path("projects/<uuid:project_id>/enrollments/", views.EnrollmentView.as_view(), name="enrollments"),
    path("staff/", views.StaffListView.as_view(), name="staff"),
    path("teams/", views.TeamListView.as_view(), name="teams"),
    path("teams/<uuid:team_id>/members/", views.TeamMemberView.as_view(), name="team-members"),
    path("budgets/", views.BudgetListView.as_view(), name="budgets"),
    path("budgets/<uuid:budget_id>/lines/", views.BudgetLineView.as_view(), name="budget-lines"),
    path("budgets/<uuid:budget_id>/activate/", views.BudgetActivateView.as_view(), name="budget-activate"),
    path("projects/<uuid:project_id>/budget-summary/", views.BudgetSummaryView.as_view(), name="budget-summary"),
    path("expenses/", views.ExpenseListView.as_view(), name="expenses"),
    path("expenses/<uuid:expense_id>/", views.ExpenseDetailView.as_view(), name="expense"),
    path("expenses/<uuid:expense_id>/submit/", views.ExpenseSubmitView.as_view(), name="expense-submit"),
    path("expenses/<uuid:expense_id>/approve/", views.ExpenseApproveView.as_view(), name="expense-approve"),
    path("expenses/<uuid:expense_id>/reject/", views.ExpenseRejectView.as_view(), name="expense-reject"),
    path("projects/<uuid:project_id>/documents/", views.DocumentView.as_view(), name="documents"),
    path("projects/<uuid:project_id>/donor-report.pdf", views.DonorReportView.as_view(), name="donor-report"),
    path("exports/activities.xlsx", views.ActivitiesExportView.as_view(), name="export-activities"),
    path("exports/expenses.xlsx", views.ExpensesExportView.as_view(), name="export-expenses"),
    path("exports/beneficiaries.xlsx", views.BeneficiariesExportView.as_view(), name="export-beneficiaries"),
]
