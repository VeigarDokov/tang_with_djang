"""Podaci za trazilice (SEO) dostupni u svim predloscima."""
from django.conf import settings


def seo(request):
    return {
        "SR_SITE_URL": settings.SR_SITE_URL,
        "GOOGLE_VERIFIKACIJA": settings.GOOGLE_VERIFIKACIJA,
    }
