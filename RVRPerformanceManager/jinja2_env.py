"""
Jinja2 environment configuration for rvr_performance project.
"""

from django.templatetags.static import static
from django.urls import reverse
from django.contrib.messages import get_messages
from jinja2 import Environment
from django.template.backends.jinja2 import Jinja2

def environment(**options):
    env = Environment(**options)
    env.globals.update({
        'static': static,
        'csrf_token': lambda request: request.META.get('CSRF_COOKIE'),
        'url': lambda name, *args, **kwargs: reverse(name, args=args, kwargs=kwargs),
        'get_messages': get_messages,
    })
    # env = Jinja2(**options).env
    # env.globals.update({
    #     'csrf_token': lambda request: from django.middleware.csrf import get_token; return get_token(request),
    # })
    return env