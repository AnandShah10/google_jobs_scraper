from django.shortcuts import render,redirect
from django.contrib.auth.forms import UserCreationForm,AuthenticationForm
from django.contrib.auth import login,logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from .models import JobCard

import re
import pandas as pd
import time
from datetime import datetime, timedelta
import requests

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

"""Parse 'Posted' date string to a date object"""
def parse_posted_date(posted_str):
    today = datetime.today()
    posted_str = posted_str.lower().strip()

    if "just" in posted_str:
        return today.date()
    elif "day" in posted_str:
        try:
            num_days = int(posted_str.split()[0].replace('+', ''))
            return (today - timedelta(days=num_days)).date()
        except:
            return None  # fallback
    else:
        return None  # unexpected format

"""For scraping jobs from Google  and storing in database"""
@login_required
def get_jobs(request): 
    print("Getting jobs...")
    roletype = request.POST.get('roletype','')
    # --- Setup Options ---
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/116 Safari/537.36")

    driver = webdriver.Chrome(options=options)
    re.sub(' ','+',roletype)
    # --- Open Google Jobs page ---
    url = f"https://www.google.com/search?q=google+jobs+{roletype}&ibp=htl;jobs"
    driver.get(url)
    print("Page loaded")

    time.sleep(5)  # Wait for content to load

    # --- XPaths to extract ---
    xpaths = {
 'Role'            :"./div/div/div[contains(@class,'tNxQIb PUpOsf')]",
 'Company'         :"./div/div/div[contains(@class,'wHYlTd MKCbgd a3jPc')]",
 'Location'        :"./div/div/div[contains(@class,'wHYlTd FqK3wc MKCbgd')]",
 'Posted'          :".//*[name()='path'][contains(@d,'M11.99')]/ancestor::div[contains(@class,'K3eUK')]/span[2]",
 'Full / Part Time':".//*[name()='path'][contains(@d,'M20 6')]/ancestor::div[contains(@class,'K3eUK')]/span[2]",
 'Salary'          :".//*[name()='path'][contains(@d,'M2 5v14h20V5H2zm18 12H4V7h16v10zm-5-5.25c1.03 0 1.87-.84 1.87-1.88S16.03 8 15 8s-1.88.84-1.88 1.88.85 1.87 1.88 1.87zm0 .5c-1.34 0-4 .69-4 2.06V16h8v-1.69c0-1.37-2.66-2.06-4-2.06z')]/ancestor::div[contains(@class,'K3eUK')]/span[2]",
#  'Description'    :"//div[@class='NgUYpe']"
    }

    data = {key: [] for key in xpaths}
    jobs_to_do = 100
    jobs_done = 0

    # --- Find job items ---
    job_list_xpath = "//div[@data-ved]//div//a//span[2]"
    print("Finding job cards...")
    while jobs_done < jobs_to_do:
        job_cards = driver.find_elements(By.XPATH, job_list_xpath)
        print(f"Found {len(job_cards)} job cards so far.")
        for job in job_cards[jobs_done:]:
            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", job)
                time.sleep(0.5)
                # job.click()
                # time.sleep(5)

                # try:
                #     show_full_desc_button = driver.find_element(By.XPATH, "//div[contains(@class, 'nNzjpf-cS4Vcb-PvZLI-QaAxMd-haAclf')]")
                #     if show_full_desc_button.is_displayed():
                #         print("Clicking 'Show full description' button.")
                #         show_full_desc_button.click()
                #         time.sleep(2)  # Wait for full description to load
                # except:
                #     print("No 'Show full description' button found.")

                for key, path in xpaths.items():
                    try:
                        el = job.find_element(By.XPATH, path)
                        val = el.text.strip()
                    except NoSuchElementException:
                        val = "N/A"
                        print(f"{key} not found for job {jobs_done + 1}")

                    data[key].append(val)

                jobs_done += 1
                print(f"Jobs done: {jobs_done}/{jobs_to_do}", end='\r')

                # try:
                #     close_button = driver.find_element(By.XPATH, "//div[contains(@class, 'ioQ39e wv9iH MjJqGe cd29Sd')]")
                #     close_button.click()
                # except:
                #     pass 

                if jobs_done >= jobs_to_do:
                    break
            except Exception as e:
                print(f"Error: {e}")
                continue
        print(f"\nTotal jobs collected: {jobs_done}")
        # Scroll to bottom to load more
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        try:
            WebDriverWait(driver, 10).until(
                lambda d: len(d.find_elements(By.XPATH, job_list_xpath)) > len(job_cards)
            )
        except:
            print("No more new jobs loaded — ending scroll.")
            break

    driver.quit()

    # --- Create DataFrame ---
    df = pd.DataFrame(data)
    df[['Location', 'Source']] = df['Location'].str.split('•', expand=True)
    df.drop(df[df['Role'] == 'N/A'].index, inplace=True)
    df['Posted'] = df['Posted'].apply(parse_posted_date)
    df['Source'] = df['Source'].str.replace(r'\bvia\b', '', regex=True).str.strip()
    # df.to_csv("google_jobs.csv", index=False)
    print(df)
    # --- Store in Database ---
    for _, row in df.iterrows():
        if JobCard.objects.filter(name=row['Role']).exists():
            continue
        JobCard.objects.create(
            name=row['Role'],
            jobtype=roletype,
            description='',
            status='active',
            company=row['Company'],
            location=row['Location'].strip() if pd.notna(row['Location']) else 'Not Specified',
            source=row['Source'].strip() if pd.notna(row['Source']) else 'Not Specified',
            posted_at=row['Posted'] if pd.notna(row['Posted']) else None,
            user=request.user if request and request.user.is_authenticated else None,
            salary=row['Salary'].strip() if pd.notna(row['Salary']) else 'Not Specified',
            employment_type=row['Full / Part Time'].strip() if pd.notna(row['Full / Part Time']) else 'full-time'
        )
        print(f"Added job: {row['Role']}")
    return redirect('jobcard')

"""For creating job card manually"""
@login_required
def createJobCard(request):
    print("Creating JobCard...")
    if request.method == "POST":
        data= request.POST
        print(data)
        name = data.get('name')
        status = data.get('status','active')
        description = data.get('description')
        location = data.get('location','Not Specified')
        origin = data.get('source','Not Specified')
        company = data.get('company','Not Specified')
        jobtype = data.get('jobtype')
        posted_at = data.get('posted_at','')
        salary = data.get('salary','Not Specified')
        employment_type = data.get('employment_type','full-time')
        status = data.get('status','active')
        if name and jobtype:
                JobCard.objects.create(
                    name=name,
                    status=status,
                    description=description,
                    jobtype=jobtype,
                    user=request.user,
                    location=location,
                    source=origin,
                    company=company,
                    posted_at=posted_at if posted_at else None,
                    salary=salary,
                    employment_type=employment_type,
                )
    else:
        return render(request,'jobCreationForm.html')
    return redirect('jobcard')

"""For generating proposal using OpenAI"""
@login_required
def generateProposal(request):
    data = request.POST
    name = data.get('name')
    cname = data.get('cname','')
    jobtype = data.get('jobtype','General')
    # content = f"""
    #     Dear {cname} Hiring Team,

    #     I am writing to express my interest in the {name} position under the {jobtype} category.
    #     With a strong background in {jobtype} and a passion for delivering high-quality results,
    #     I am confident that my experience and skills align with your expectations. I look forward to the opportunity to contribute.

    #     Best regards,
    #     {request.user.get_full_name() or request.user.username}
    #     """
    prompt = f"""
    Generate a professional job proposal email for the position of {name} in the field of {jobtype}. The email should be addressed to the hiring team and should highlight relevant skills and experiences that make the candidate a strong fit for the role. The tone should be formal and enthusiastic, expressing genuine interest in the position. Conclude the email with a polite closing statement and the candidate's name, which is {request.user.get_full_name() or request.user.username}.
    Note use data provided to create a unique proposal.
    data:{data}
    """
    url = 'https://api.openai.com/v1/chat/completions'
    api_key = ''

    # Define the headers
    headers = {
    'Content-Type': 'application/json',
    'Authorization': f'Bearer {api_key}',
    }

    data = {
    "model": "gpt-4",  # or "gpt-3.5-turbo" if you prefer
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": prompt}
    ],
    "temperature": 0.7
    }

    # Make the request
    response = requests.post(url, headers=headers, json=data)

    # Check if successful
    if response.status_code == 200:
        reply = response.json()
        proposal_text = reply['choices'][0]['message']['content']
        print("Generated Proposal:\n")
        print(proposal_text)
        return proposal_text
    else:
        print(f"Request failed: {response.status_code}")
        print(response.text)
        return "Error generating proposal."
    
"""For sending email"""
@login_required
def sendMail(to_email,subject,content):
    send_mail(
    subject=subject,
    message=content,
    from_email='shahanand1072004@gmail.com',
    recipient_list=[to_email],
    fail_silently=False,
)

"""For creating and sending proposal"""
@login_required
def createProposal(request):
    email = request.POST.get('cemail')
    content = generateProposal(request)
    try:
        sendMail(to_email=email,subject="Job Proposal",content=content)
    except Exception as e:
        print("Error sending email:", e)

"""For signing up user"""
def signup(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request,user)
            return redirect('dashbord')
    else:
        form = UserCreationForm()
    return render(request,'signup.html',{"form":form})

"""For logging in user"""
def loginUSer(request):
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request,user)
            return redirect('dashbord')
    else:
        form = AuthenticationForm()
    return render(request,'login.html',{"form":form}) 

"""For logging out user"""
@login_required
def logoutUser(request):
    logout(request)
    return redirect('login')

@login_required
def home(request):
    return redirect("dashbord")

"""For dashbord view"""
@login_required
def dashbord(request):
    if request.user.username == 'admin':
        jobs = JobCard.objects.all()
        active_jobs = JobCard.objects.filter(status='active').count()
        disabled_jobs = JobCard.objects.filter(status='disabled').count()
    else:
        jobs = JobCard.objects.filter(user=request.user)
        active_jobs = JobCard.objects.filter(status='active',user=request.user).count()
        disabled_jobs = JobCard.objects.filter(status='disabled',user=request.user).count()
    total_jobs = jobs.count()
    return render(request,'dashbord.html',{'jobs':jobs,'active_jobs':active_jobs,'disabled_jobs':disabled_jobs,'total_jobs':total_jobs})

"""For job card view and filtering"""
@login_required
def jobcard(request):
    if request.user.username == 'admin':
        jobs = JobCard.objects.all().order_by('-created_at')
    else:
        jobs = JobCard.objects.filter(user=request.user).order_by('-created_at')
    jobpost = request.GET.get('name')
    jobtype = request.GET.get('jobtype')
    location = request.GET.get('location')
    source = request.GET.get('source')
    #FIltering
    if jobpost:
        jobs = jobs.filter(name__icontains=jobpost).order_by('-created_at')
    if jobtype:
        jobs = jobs.filter(jobtype__icontains=jobtype).order_by('-created_at')
    if location:
        jobs = jobs.filter(location__icontains=location).order_by('-created_at')
    if source:
        jobs = jobs.filter(source__icontains=source).order_by('-created_at')
    context = {
        'jobs': jobs,
        'jobpost_value': jobpost or '',
        'jobtype_value': jobtype or '',
        'location_value': location or '',
        'source_value': source or '',

    }
    return render(request,'jobcard.html',context)

"""For proposal form and sending proposal"""
@login_required
def proposalform(request):
    if request.method == "POST":
        createProposal(request)
        return redirect('dashbord')
    else:
        return render(request,'proposalform.html',{'user':request.user})