from django.urls import path
from .views import (
    LoginView, ProjectListCreateView, BudgetFileUploadView,
    DrawingFileUploadView, ProjectFilesView, ProjectCompareView
)
from django.views.generic import TemplateView

urlpatterns = [
    path('api/login/', LoginView.as_view(), name='api_login'),
    path('api/projects/', ProjectListCreateView.as_view(), name='api_projects'),
    path('api/projects/<int:project_id>/upload/budget/', BudgetFileUploadView.as_view(), name='upload_budget'),
    path('api/projects/<int:project_id>/upload/drawing/', DrawingFileUploadView.as_view(), name='upload_drawing'),
    path('api/projects/<int:project_id>/files/', ProjectFilesView.as_view(), name='project_files'),
    path('api/projects/<int:project_id>/compare/', ProjectCompareView.as_view(), name='project_compare'),
    path('login/', TemplateView.as_view(template_name='xc_dahai/login.html'), name='login'),
    path('workspace/', TemplateView.as_view(template_name='xc_dahai/projects.html'), name='workspace'),
    path('project/<int:pk>/', TemplateView.as_view(template_name='xc_dahai/project_detail.html'), name='project_detail'),
]