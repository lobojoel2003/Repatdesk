"""The only template tags available inside editable letter templates.

Django's default tag library includes tags such as ``{% debug %}``,
``{% include %}`` and ``{% load %}`` that have no place in a letter, so letter
templates get this short allow-list instead.
"""

from django.template import Library, defaulttags

register = Library()

register.tag("if", defaulttags.do_if)
register.tag("for", defaulttags.do_for)
register.tag("with", defaulttags.do_with)
register.tag("firstof", defaulttags.firstof)
register.tag("comment", defaulttags.comment)
register.tag("now", defaulttags.now)
register.tag("spaceless", defaulttags.spaceless)
