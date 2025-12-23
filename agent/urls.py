from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('logout/', views.logoutUser, name='logout'),
    path('login/', views.loginUSer, name='login'),
    path('signup/', views.signup, name='signup'),
    path('dashbord',views.dashbord,name='dashbord'),
    path('jobcard',views.jobcard,name='jobcard'),
    path('proposalform',views.proposalform, name='proposalform'),
    path('createjobcard',views.createJobCard,name='create_jobcard'),
    path('get_jobs',views.get_jobs,name='get_jobs'),
]
