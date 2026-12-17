from django import forms

from .models import Chemical, InventoryRecord, StorageLocation


class ChemicalForm(forms.ModelForm):
    class Meta:
        model = Chemical
        fields = [
            "name",
            "cas_number",
            "formula",
            "molecular_weight",
            "hazard_information",
        ]

    def clean_cas_number(self):
        value = self.cleaned_data.get("cas_number")
        return value or None


class InventoryForm(forms.ModelForm):
    class Meta:
        model = InventoryRecord
        fields = ["chemical", "storage_location", "quantity", "unit"]

    def __init__(self, *args, department=None, **kwargs):
        super().__init__(*args, **kwargs)
        if department:
            self.fields["storage_location"].queryset = StorageLocation.objects.filter(
                department=department,
                institution_id=department.institution_id,
            )
        else:
            self.fields["storage_location"].queryset = StorageLocation.objects.none()


class TransactionForm(forms.Form):
    transaction_type = forms.ChoiceField(
        choices=[
            ("add", "Add stock"),
            ("remove", "Remove stock"),
            ("adjust", "Set quantity"),
        ]
    )
    quantity = forms.DecimalField(
        min_value=0,
        max_digits=14,
        decimal_places=3,
    )
    note = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
