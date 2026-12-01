from django import template
from apps.articles.presentation import render_body

register = template.Library()


@register.filter
def editorial_body(value):
    return render_body(value)
