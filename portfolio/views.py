from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactForm
from .models import Profile, Project, Skill


def home(request):
    profile = Profile.objects.first() or Profile()
    form = ContactForm()

    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Merci pour votre message. Je vous répondrai bientôt.")
            return redirect("home")

    context = {
        "profile": profile,
        "projects": Project.objects.all(),
        "skills": Skill.objects.all(),
        "form": form,
    }
    return render(request, "portfolio/home.html", context)
