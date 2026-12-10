from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import UserProfile
from .security import normalize_answer


class RegisterForm(UserCreationForm):
    """فرم ثبت‌نام کاربر جدید با سؤال امنیتی."""

    security_question = forms.ChoiceField(
        choices=UserProfile.SECURITY_QUESTIONS,
        label="سؤال امنیتی",
        widget=forms.Select(),
    )
    security_answer = forms.CharField(
        max_length=200,
        label="جواب سؤال امنیتی",
        widget=forms.TextInput(
            attrs={
                "placeholder": "جوابت رو وارد کن",
                "autocomplete": "off",
            }
        ),
    )

    class Meta:
        model = User
        fields = ("username", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # برچسب‌ها و placeholder ها
        self.fields["username"].label = "نام کاربری"
        self.fields["username"].widget.attrs.update(
            {
                "placeholder": "username",
                "autocomplete": "username",
            }
        )

        self.fields["password1"].label = "رمز عبور"
        self.fields["password1"].widget.attrs.update(
            {
                "placeholder": "مثلاً: MyPass@2024",
                "autocomplete": "new-password",
            }
        )

        self.fields["password2"].label = "تکرار رمز عبور"
        self.fields["password2"].widget.attrs.update(
            {
                "placeholder": "همون رمز رو تکرار کن",
                "autocomplete": "new-password",
            }
        )

    def clean_security_answer(self):
        """طول جواب رو روی نسخه‌ی نرمال‌شده چک می‌کنه."""
        answer = self.cleaned_data.get("security_answer", "")
        if len(normalize_answer(answer)) < 3:
            raise forms.ValidationError("جواب خیلی کوتاهه!")
        return answer

    def save(self, commit=True):
        """کاربر و پروفایلش رو بساز (جواب امنیتی هش می‌شه)."""
        user = super().save(commit=commit)

        if commit:
            profile = UserProfile(
                user=user,
                security_question=self.cleaned_data["security_question"],
            )
            profile.set_security_answer(self.cleaned_data["security_answer"])
            profile.save()

        return user
