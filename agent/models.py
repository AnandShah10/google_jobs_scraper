from django.db import models
from django.contrib.auth import get_user_model
# Create your models here.
User = get_user_model()

class JobCard(models.Model):
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20,choices=[('active','Active'),('inactive','Inactive')],default='active')
    description= models.TextField()
    jobtype = models.CharField(max_length=100)
    location = models.CharField(max_length=100,default='Not Specified')
    source = models.CharField(max_length=100,default='Not Specified')
    company = models.CharField(max_length=100,default='Not Specified')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    posted_at = models.DateField(null=True, blank=True)
    salary = models.CharField(max_length=100,default='Not Specified')
    employment_type = models.CharField(max_length=100,default='full-time')

    def __str__(self):
        return self.name