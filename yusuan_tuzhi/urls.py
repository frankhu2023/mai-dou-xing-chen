from django.urls import path
from .views import *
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
    path('api/users/', UserRoleListView.as_view(), name='user_list'),
    path('api/users/<int:user_id>/role/', UserRoleListView.as_view(), name='update_role'),
    path('role-center/', TemplateView.as_view(template_name='xc_dahai/role_center.html'), name='role_center'),
    path('api/roles/', RoleListView.as_view(), name='role_list'),
    path('api/users/', UserCreateView.as_view(), name='user_create'),  # 注意：与之前的列表视图可能冲突，需要区分
    path('api/batch-upload/', BatchUploadView.as_view(), name='batch_upload'),
    path('api/projects/<int:project_id>/files/<int:file_id>/delete/<str:file_type>/', FileDeleteView.as_view(), name='file_delete'),
]