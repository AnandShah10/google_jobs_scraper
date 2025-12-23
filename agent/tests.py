from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from .models import JobCard
from datetime import date
from unittest.mock import patch, MagicMock

class JobCardTestCase(TestCase):

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.admin = User.objects.create_user(username='admin', password='adminpass')
        
        JobCard.objects.create(
            name="Software Engineer",
            status="active",
            description="Develop software",
            jobtype="IT",
            user=self.user,
            location="Remote",
            source="LinkedIn",
            company="TestCompany",
            posted_at=date.today(),
            salary="100000",
            employment_type="full-time",
        )

    def test_jobcard_view_requires_login(self):
        response = self.client.get(reverse('jobcard'))
        self.assertRedirects(response, '/login/?next=/jobcard')

    def test_jobcard_view_logged_in(self):
        self.client.login(username='testuser', password='testpass')
        response = self.client.get(reverse('jobcard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Software Engineer")

    def test_create_jobcard(self):
        self.client.login(username='testuser', password='testpass')
        response = self.client.post(reverse('create_jobcard'), {
            'name': 'Data Analyst',
            'jobtype': 'Data',
            'description': 'Analyze data',
            'location': 'Remote',
            'source': 'Indeed',
            'company': 'DataCorp',
            'posted_at': '',
            'salary': '90000',
            'employment_type': 'full-time',
            'status': 'active',
        })
        self.assertEqual(JobCard.objects.count(), 2)
        self.assertRedirects(response, reverse('jobcard'))

    def test_filter_jobcards(self):
        self.client.login(username='testuser', password='testpass')
        response = self.client.get(reverse('jobcard') + '?jobtype=IT')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Software Engineer")
        response = self.client.get(reverse('jobcard') + '?jobtype=Data')
        self.assertNotContains(response, "Software Engineer")


class ScrapingViewTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.client.login(username='testuser', password='testpass')

    @patch('agent.views.webdriver.Chrome')
    def test_get_jobs_view_mocked(self, mock_chrome):
        # Mock the driver and its methods
        mock_driver = MagicMock()
        mock_chrome.return_value = mock_driver

        # Mock job cards
        fake_job = MagicMock()
        def fake_find_element(by, xpath):
            mock_element = MagicMock()
            if "MKCbgd" in xpath:  # Company or Location (they share some class names)
                mock_element.text = "New York • LinkedIn"
            elif "K3eUK" in xpath:
                mock_element.text = "1 day ago"
            else:
                mock_element.text = "Test Value"
            return mock_element

        fake_job.find_element.side_effect = fake_find_element
        mock_driver.find_elements.return_value = [fake_job] * 3

        response = self.client.post(reverse('get_jobs'), {
            'roletype': 'developer'
        })

        # The view should redirect to 'jobcard' (check the name matches your urls.py)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith('/jobcard'))  # or reverse('jobcard')

        # Optional: check if jobs were created
        self.assertEqual(JobCard.objects.count(), 1)
    
class ProposalTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.client.login(username='testuser', password='testpass')

    @patch('agent.views.sendMail')
    @patch('agent.views.requests.post')
    def test_proposal_generation_and_email_sending(self, mock_post, mock_sendMail):
        # --- Mock the OpenAI API response ---
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "choices": [{
                "message": {
                    "content": "Dear Company, I am excited to apply..."
                }
            }]
        }

        # --- Prepare POST data ---
        post_data = {
            'name': 'Software Engineer',
            'cname': 'OpenAI',
            'jobtype': 'AI Research',
            'cemail': 'recruiter@example.com'
        }

        response = self.client.post(reverse('proposalform'), post_data)

        # --- Assertions ---
        self.assertEqual(response.status_code, 302)  # should redirect
        self.assertTrue(mock_post.called, "OpenAI API was not called.")
        self.assertTrue(mock_sendMail.called, "Email was not sent.")

        # Check email content
        args, kwargs = mock_sendMail.call_args
        self.assertEqual(kwargs['subject'], "Job Proposal")
        self.assertIn("Dear Company", kwargs['content'])  # from mock proposal
