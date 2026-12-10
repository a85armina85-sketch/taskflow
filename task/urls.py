from django.urls import path
from .views import (
    TaskListView,
    TaskToggleAPIView,
    TaskCreateAPIView,
    TaskUpdateAPIView,
    TaskDeleteAPIView,
    TagListCreateAPIView,
    TagDeleteAPIView,
)

urlpatterns = [
    path("", TaskListView.as_view(), name="task_list"),
    # Task APIs
    path("api/tasks/create/", TaskCreateAPIView.as_view(), name="task_create"),
    path("api/tasks/<int:pk>/toggle/", TaskToggleAPIView.as_view(), name="task_toggle"),
    path("api/tasks/<int:pk>/update/", TaskUpdateAPIView.as_view(), name="task_update"),
    path("api/tasks/<int:pk>/delete/", TaskDeleteAPIView.as_view(), name="task_delete"),
    # Tag APIs
    path("api/tags/", TagListCreateAPIView.as_view(), name="tag_list_create"),
    path("api/tags/<int:pk>/delete/", TagDeleteAPIView.as_view(), name="tag_delete"),
]
