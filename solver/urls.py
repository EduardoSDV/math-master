from django.urls import path
from . import views

urlpatterns = [
    path('',           views.index,      name='home'),
    path('solve/',     views.solve_view, name='solve'),
    path('graph/',     views.graph_view, name='graph'),
    path('graph/data', views.graph_data, name='graph_data'),
]
