from django.conf import settings


def site_settings(request):
    return {
        "site_url": settings.SITE_URL,
        "contact_recipients": settings.CONTACT_FORM_RECIPIENTS,
        "about_profile": {
            "name": settings.ABOUT_AUTHOR_NAME,
            "role": settings.ABOUT_AUTHOR_ROLE,
            "academic_background": settings.ABOUT_AUTHOR_ACADEMIC_BACKGROUND,
            "github_url": settings.ABOUT_AUTHOR_GITHUB_URL,
            "linkedin_url": settings.ABOUT_AUTHOR_LINKEDIN_URL,
        },
    }
