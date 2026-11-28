from django import forms
from .models import CoinBundle, PaymentMethod, CoinPaymentRequest


class CoinPaymentActivationForm(forms.ModelForm):
    bundle = forms.ModelChoiceField(
        queryset=CoinBundle.objects.filter(is_active=True).order_by('order', 'price_zar'),
        empty_label="-- Select Coin Bundle --",
        widget=forms.Select(attrs={'class': 'form-input form-select input-control', 'id': 'id_bundle'}),
        help_text="Select the bundle you paid for"
    )
    payment_method = forms.ModelChoiceField(
        queryset=PaymentMethod.objects.filter(is_active=True).order_by('order'),
        empty_label="-- Select Payment Method Used --",
        widget=forms.Select(attrs={'class': 'form-input form-select input-control', 'id': 'id_payment_method'}),
        help_text="Select the banking/payment method you used to transfer funds"
    )
    reference_number = forms.CharField(
        max_length=120,
        widget=forms.TextInput(attrs={
            'class': 'form-input input-control', 
            'placeholder': 'e.g. Bank Ref, EFT Transaction ID, or Deposit Name',
            'id': 'id_reference_number'
        }),
        help_text="The reference or receipt ID shown on your bank confirmation"
    )
    proof_of_payment = forms.FileField(
        required=True,
        widget=forms.FileInput(attrs={
            'class': 'form-input pop-file-input input-control',
            'accept': 'image/*,.pdf',
            'id': 'id_proof_of_payment',
            'required': 'required'
        }),
        error_messages={
            'required': 'Submitting Proof of Payment (POP) is mandatory. A reference number alone is not sufficient; please attach your deposit receipt or screenshot.'
        },
        help_text="Mandatory: Upload your official bank receipt or transaction screenshot (PDF, PNG, JPG up to 10MB)."
    )
    student_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-input input-control', 
            'rows': 2, 
            'placeholder': 'Optional: Add any notes for the admin verifier'
        })
    )

    class Meta:
        model = CoinPaymentRequest
        fields = ['bundle', 'payment_method', 'reference_number', 'proof_of_payment', 'student_notes']

    def clean_proof_of_payment(self):
        file = self.cleaned_data.get('proof_of_payment')
        if not file:
            raise forms.ValidationError(
                "Proof of payment is mandatory. You must attach your receipt or payment screenshot, not just a reference number."
            )
        # 10MB limit
        if file.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Proof of payment file size must not exceed 10MB.")
        return file

    def clean(self):
        cleaned_data = super().clean()
        pop = cleaned_data.get('proof_of_payment')
        if not pop and not self.errors.get('proof_of_payment'):
            self.add_error(
                'proof_of_payment',
                "Proof of payment is mandatory. A reference number alone is not sufficient."
            )
        return cleaned_data
