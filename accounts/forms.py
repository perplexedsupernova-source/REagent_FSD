from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, Institution, Department
class IndividualSignupForm(UserCreationForm):
    institution = forms.ModelChoiceField(queryset=Institution.objects.filter(status=Institution.Status.APPROVED))
    department = forms.ModelChoiceField(queryset=Department.objects.none())
    role = forms.ChoiceField(choices=[(User.Role.STUDENT,"Student"),(User.Role.STAFF,"Inventory Staff"),(User.Role.HEAD,"Institution Head")])
    class Meta: model=User; fields=("username","first_name","last_name","email","institution","department","role","password1","password2")
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        inst=self.data.get("institution") or self.initial.get("institution")
        if inst:
            try: self.fields["department"].queryset=Department.objects.filter(institution_id=int(inst))
            except (ValueError,TypeError): pass
class InstitutionSignupForm(forms.Form):
    institution_name=forms.CharField(max_length=200)
    institution_type=forms.CharField(max_length=100,required=False)
    address=forms.CharField(widget=forms.Textarea,required=False)
    contact_email=forms.EmailField()
    admin_username=forms.CharField(max_length=150)
    admin_first_name=forms.CharField(max_length=150)
    admin_last_name=forms.CharField(max_length=150)
    admin_email=forms.EmailField()
    password=forms.CharField(widget=forms.PasswordInput)
