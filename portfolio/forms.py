from django import forms

from .models import ContactMessage


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Votre nom"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "vous@exemple.fr"}),
            "subject": forms.TextInput(attrs={"placeholder": "Le sujet de votre message"}),
            "message": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Parlez-moi de votre projet…"}
            ),
        }
